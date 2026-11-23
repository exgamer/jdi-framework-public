package tariff

import (
	"errors"
	"net/http"

	adminmiddleware "example.com/parking-service/internal/entrypoints/admin/http/middleware"
	"example.com/parking-service/pkg/httprequest"
	"example.com/parking-service/pkg/httpresponse"
	"example.com/parking-service/pkg/requestbody"
)

// errNoPartnerScope Маршрут собран без ResolveAdminPartnersMiddleware — 500, не «без ограничения»
var errNoPartnerScope = errors.New("partner scope: not in context, ResolveAdminPartnersMiddleware is missing on the route")

func NewHandler(
	tariffs tariffService,
	createTariff createTariffWorkflow,
	setDefaultTariff tariffTransition,
	deactivateTariff tariffTransition,
	response *httpresponse.Writer,
) *Handler {
	return &Handler{
		tariffs:          tariffs,
		createTariff:     createTariff,
		setDefaultTariff: setDefaultTariff,
		deactivateTariff: deactivateTariff,
		response:         response,
	}
}

// Handler Админка тарифов; контракт и коды ответов — api/swagger.yaml (генерирует swag по аннотациям)
//
// Author: First Last <name@example.com>
type Handler struct {
	tariffs          tariffService
	createTariff     createTariffWorkflow
	setDefaultTariff tariffTransition
	deactivateTariff tariffTransition
	response         *httpresponse.Writer
}

// Index Тарифы партнёров администратора, новые первыми
//
//	@Summary		Список тарифов
//	@Description	Только тарифы партнёров администратора, новые первыми; partner_id чужого партнёра — 403
//	@Tags			admin-tariff
//	@Produce		json
//	@Param			partner_id	query	int	false	"ID партнёра"
//	@Param			page		query	int	false	"Страница, 0 — первая (до 10000)"
//	@Param			per_page	query	int	false	"Записей на странице, 0 — 20 (до 100)"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success		200	{object}	tariffListResponse
//	@Failure		400	{object}	errorResponse
//	@Failure		413	{object}	errorResponse
//	@Failure		415	{object}	errorResponse
//	@Failure		422	{object}	errorResponse
//	@Failure		500	{object}	errorResponse
//	@Router			/admin/v1/tariffs [get]
func (h *Handler) Index(w http.ResponseWriter, r *http.Request) {
	request, fields := parseIndexRequest(r.URL.Query())
	if len(fields) > 0 {
		h.response.ValidationError(w, r, fields)

		return
	}

	scope, ok := adminmiddleware.PartnerScopeFromContext(r.Context())
	if !ok {
		h.response.InternalError(w, r, errNoPartnerScope)

		return
	}

	paginated, err := h.tariffs.Paginated(r.Context(), indexRequestToSearch(request, scope))
	if err != nil {
		h.response.Failure(w, r, err)

		return
	}

	h.response.List(w, r, paginatedToData(paginated), listMeta(request, paginated))
}

// View Тариф чужого партнёра — 404, как несуществующий
//
//	@Summary	Тариф по ID
//	@Tags		admin-tariff
//	@Produce	json
//	@Param		id	path	int	true	"ID тарифа"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success	200	{object}	tariffResponse
//	@Failure	400	{object}	errorResponse
//	@Failure	404	{object}	errorResponse
//	@Failure	413	{object}	errorResponse
//	@Failure	415	{object}	errorResponse
//	@Failure	422	{object}	errorResponse
//	@Failure	500	{object}	errorResponse
//	@Router		/admin/v1/tariffs/{id} [get]
func (h *Handler) View(w http.ResponseWriter, r *http.Request) {
	id, ok := httprequest.PathID(r, idParam)
	if !ok {
		h.response.ValidationError(w, r, invalidIDFields())

		return
	}

	scope, ok := adminmiddleware.PartnerScopeFromContext(r.Context())
	if !ok {
		h.response.InternalError(w, r, errNoPartnerScope)

		return
	}

	tariff, err := h.tariffs.GetByID(r.Context(), id, scope)
	if err != nil {
		h.response.Failure(w, r, err)

		return
	}

	h.response.Data(w, r, http.StatusOK, tariffToData(tariff))
}

// Create Тариф создаётся активным и не по умолчанию; partner_id вне скоупа — 403
//
//	@Summary		Создать тариф
//	@Description	Партнёр не найден или отключён, валюта не партнёра, цена выше лимита реестра — 422
//	@Tags			admin-tariff
//	@Accept			json
//	@Produce		json
//	@Param			body	body	createRequest	true	"Тариф"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success		201	{object}	tariffResponse
//	@Failure		400	{object}	errorResponse
//	@Failure		413	{object}	errorResponse
//	@Failure		415	{object}	errorResponse
//	@Failure		422	{object}	errorResponse
//	@Failure		500	{object}	errorResponse
//	@Failure		502	{object}	errorResponse
//	@Failure		503	{object}	errorResponse
//	@Failure		504	{object}	errorResponse
//	@Router			/admin/v1/tariffs [post]
func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	var request createRequest
	if err := requestbody.Decode(w, r, &request); err != nil {
		h.response.BodyError(w, r, err)

		return
	}

	if fields := request.validate(); len(fields) > 0 {
		h.response.ValidationError(w, r, fields)

		return
	}

	scope, ok := adminmiddleware.PartnerScopeFromContext(r.Context())
	if !ok {
		h.response.InternalError(w, r, errNoPartnerScope)

		return
	}

	// Сверка того же значения, что проверила middleware: тело разобрано здесь заново
	if !scope.Allows(request.PartnerID) {
		h.response.Error(w, r, http.StatusForbidden, "нет доступа к партнёру")

		return
	}

	tariff, err := h.createTariff.Exec(r.Context(), createRequestToParams(request))
	if err != nil {
		h.response.Failure(w, r, err)

		return
	}

	h.response.Data(w, r, http.StatusCreated, tariffToData(tariff))
}

// Update Частичное обновление названия и доп. времени; тариф чужого партнёра — 404
//
//	@Summary	Изменить тариф
//	@Tags		admin-tariff
//	@Accept		json
//	@Produce	json
//	@Param		id		path	int				true	"ID тарифа"
//	@Param		body	body	updateRequest	true	"Изменяемые поля"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success	200	{object}	tariffResponse
//	@Failure	400	{object}	errorResponse
//	@Failure	404	{object}	errorResponse
//	@Failure	413	{object}	errorResponse
//	@Failure	415	{object}	errorResponse
//	@Failure	422	{object}	errorResponse
//	@Failure	500	{object}	errorResponse
//	@Router		/admin/v1/tariffs/{id} [patch]
func (h *Handler) Update(w http.ResponseWriter, r *http.Request) {
	id, ok := httprequest.PathID(r, idParam)
	if !ok {
		h.response.ValidationError(w, r, invalidIDFields())

		return
	}

	var request updateRequest
	if err := requestbody.Decode(w, r, &request); err != nil {
		h.response.BodyError(w, r, err)

		return
	}

	if fields := request.validate(); len(fields) > 0 {
		h.response.ValidationError(w, r, fields)

		return
	}

	scope, ok := adminmiddleware.PartnerScopeFromContext(r.Context())
	if !ok {
		h.response.InternalError(w, r, errNoPartnerScope)

		return
	}

	tariff, err := h.tariffs.Update(r.Context(), id, scope, updateRequestToPatch(request))
	if err != nil {
		h.response.Failure(w, r, err)

		return
	}

	h.response.Data(w, r, http.StatusOK, tariffToData(tariff))
}

// SetDefault Переход «тариф по умолчанию»; отключённый или параллельная смена — 422
//
//	@Summary		Сделать тарифом по умолчанию
//	@Description	Флаг снимается с прежнего тарифа партнёра и ставится этому атомарно
//	@Tags			admin-tariff
//	@Produce		json
//	@Param			id	path	int	true	"ID тарифа"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success		200	{object}	tariffResponse
//	@Failure		400	{object}	errorResponse
//	@Failure		413	{object}	errorResponse
//	@Failure		415	{object}	errorResponse
//	@Failure		404	{object}	errorResponse
//	@Failure		422	{object}	errorResponse
//	@Failure		500	{object}	errorResponse
//	@Router			/admin/v1/tariffs/{id}/set-default [post]
func (h *Handler) SetDefault(w http.ResponseWriter, r *http.Request) {
	h.transition(w, r, h.setDefaultTariff)
}

// Deactivate Переход «отключён»; уже отключён — 422
//
//	@Summary	Отключить тариф
//	@Tags		admin-tariff
//	@Produce	json
//	@Param		id	path	int	true	"ID тарифа"
//	@Security	BearerAuth
//	@Failure	401	{object}	errorResponse
//	@Failure	403	{object}	errorResponse
//	@Success	200	{object}	tariffResponse
//	@Failure	400	{object}	errorResponse
//	@Failure	413	{object}	errorResponse
//	@Failure	415	{object}	errorResponse
//	@Failure	404	{object}	errorResponse
//	@Failure	422	{object}	errorResponse
//	@Failure	500	{object}	errorResponse
//	@Router		/admin/v1/tariffs/{id}/deactivate [post]
func (h *Handler) Deactivate(w http.ResponseWriter, r *http.Request) {
	h.transition(w, r, h.deactivateTariff)
}

func (h *Handler) transition(w http.ResponseWriter, r *http.Request, command tariffTransition) {
	id, ok := httprequest.PathID(r, idParam)
	if !ok {
		h.response.ValidationError(w, r, invalidIDFields())

		return
	}

	scope, ok := adminmiddleware.PartnerScopeFromContext(r.Context())
	if !ok {
		h.response.InternalError(w, r, errNoPartnerScope)

		return
	}

	tariff, err := command.Exec(r.Context(), id, scope)
	if err != nil {
		h.response.Failure(w, r, err)

		return
	}

	h.response.Data(w, r, http.StatusOK, tariffToData(tariff))
}
