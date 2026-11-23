package vatrate

import (
	"github.com/exgamer/gosdk-core/pkg/exception"
	"github.com/exgamer/gosdk-http-core/pkg/response"
	"github.com/exgamer/gosdk-http-core/pkg/validators"
	"github.com/gin-gonic/gin"

	vatratedomain "example.com/parking-service/internal/domains/billing/vatrate"
)

func NewHandler(vatRateService *vatratedomain.Service) *Handler {
	return &Handler{
		vatRateService: vatRateService,
	}
}

// Handler Админка ставок НДС: просмотр и создание; контракт — swagger-аннотации методов
//
// Author: First Last <name@example.com>
type Handler struct {
	vatRateService *vatratedomain.Service
}

// @Summary		Ставка НДС по ID
// @Description	Нет ставки или удалена — 404
// @Tags			admin-vat-rates
// @Produce		json
// @Param			id	path	int	true	"ID ставки НДС"
// @Security		BearerAuth
// @Success		200	{object}	vatRateResponse
// @Failure		401	{object}	structures.BadRequestErrorResponse
// @Failure		403	{object}	structures.ForbiddenErrorResponse
// @Failure		404	{object}	structures.NotFoundErrorResponse
// @Failure		422	{object}	structures.ValidationErrorResponse
// @Failure		500	{object}	structures.InternalServerResponse
// @Router			/api/admin/v1/billing/vat-rates/{id} [get]
func (h *Handler) View() gin.HandlerFunc {
	return func(c *gin.Context) {
		id, err := validators.GetIntQueryParam(c, "id")
		if err != nil {
			response.ErrorResponse(c, exception.NewValidationException(map[string]any{"id": "id должен быть положительным целым числом"}, false))

			return
		}

		vatRate, err := h.vatRateService.GetByID(c.Request.Context(), uint(id))
		if err != nil {
			response.ErrorResponse(c, err)

			return
		}

		response.Success(c, vatRateToData(vatRate))
	}
}

// @Summary		Создать ставку НДС
// @Description	Название не пустое, ставка — целые проценты от 0 до 100, иначе 422
// @Tags			admin-vat-rates
// @Accept			json
// @Produce		json
// @Param			message	body	createRequest	true	"Ставка НДС"
// @Security		BearerAuth
// @Success		201	{object}	vatRateResponse
// @Failure		400	{object}	structures.BadRequestErrorResponse
// @Failure		401	{object}	structures.BadRequestErrorResponse
// @Failure		403	{object}	structures.ForbiddenErrorResponse
// @Failure		413	{object}	structures.BadRequestErrorResponse
// @Failure		415	{object}	structures.BadRequestErrorResponse
// @Failure		422	{object}	structures.ValidationErrorResponse
// @Failure		500	{object}	structures.InternalServerResponse
// @Router			/api/admin/v1/billing/vat-rates [post]
func (h *Handler) Create() gin.HandlerFunc {
	return func(c *gin.Context) {
		request := createRequest{}
		if ok := validators.ValidateRequestBody(c, &request); !ok {
			return
		}

		vatRate, err := h.vatRateService.Create(c.Request.Context(), createRequestToParams(request))
		if err != nil {
			response.ErrorResponse(c, err)

			return
		}

		response.SuccessCreated(c, vatRateToData(vatRate))
	}
}
