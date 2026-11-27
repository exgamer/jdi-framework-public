// Тесты правил gosdk (-sdk gosdk-github): идут в каталоге сборки gocheck с профилем (engine.gocheck_tree("gosdk-github", tests=True)
// движка модуля go) — вместе с его main_test.go (checkMode).
package main

import (
	"go/token"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// check Находки gocheck по одному файлу во временном проекте с правилами gosdk (-sdk gosdk-github)
func check(t *testing.T, rel, code string) []string {
	t.Helper()

	return checkMode(t, "gosdk-github", rel, code)
}

func TestDIOutsideAssembly(t *testing.T) {
	const routes = "package tariff\n\nimport (\n\t\"github.com/exgamer/gosdk-core/pkg/app\"\n\t\"github.com/exgamer/gosdk-http-core/pkg/di\"\n)\n\nfunc SetRoutes(a *app.App) {\n\t_, _ = di.GetRouter(a.Container)\n}\n"
	const resolve = "package tariff\n\nimport (\n\t\"github.com/exgamer/gosdk-core/pkg/app\"\n\t\"github.com/exgamer/gosdk-core/pkg/di\"\n)\n\nfunc newServices(a *app.App) {\n\t_, _ = di.Resolve[*int](a.Container)\n}\n"
	const field = "package tariff\n\nimport \"github.com/exgamer/gosdk-core/pkg/app\"\n\nfunc newHandler(a *app.App) any {\n\treturn a.Container\n}\n"
	found := []struct {
		name, rel, code string
		n               int
	}{
		{"routes.go точки входа", "internal/entrypoints/admin/http/billing/tariff/routes.go", routes, 2},
		{"фабрика bootstrap", "internal/app/bootstrap/billing/tariff/services_factory.go", resolve, 2},
		{"контейнер полем в хендлере", "internal/entrypoints/admin/http/middleware/jwt_auth.go", field, 1},
		{"pkg/", "pkg/zz/zz.go", routes, 2},
	}
	for _, c := range found {
		msgs := check(t, c.rel, c.code)
		if len(msgs) != c.n || !strings.Contains(msgs[0], "(di-resolve-in-business-code)") {
			t.Errorf("%s: ждали %d di-resolve-in-business-code, получили %v", c.name, c.n, msgs)
		}
	}
	for _, rel := range []string{
		"internal/app/app.go", "internal/console/app.go", "internal/app/kernel/zz/kernel.go",
		"internal/app/bootstrap/billing/tariff/module.go", "internal/app/bootstrap/tariff/module.go",
		"internal/console/bootstrap/billing/outboxtariffevent/module.go",
		"internal/entrypoints/admin/http/billing/tariff/routes_test.go", "internal/testsupport/zz/app.go", "tests/harness/app.go",
	} {
		if msgs := check(t, rel, routes); len(msgs) != 0 {
			t.Errorf("%s: сборка или тест, ждали 0 находок, получили %v", rel, msgs)
		}
	}
	other := "package docker\n\ntype Spec struct{ Container string }\n\nfunc name(s Spec) string {\n\treturn s.Container\n}\n"
	if msgs := check(t, "internal/infrastructure/docker/spec.go", other); len(msgs) != 0 {
		t.Errorf("поле Container не из SDK: ждали 0 находок, получили %v", msgs)
	}
	ownWithApp := "package tariff\n\nimport \"github.com/exgamer/gosdk-core/pkg/app\"\n\ntype Spec struct{ Container string }\n\nfunc name(_ *app.App, s Spec) string {\n\treturn s.Container\n}\n"
	if msgs := check(t, "internal/entrypoints/admin/http/billing/tariff/spec.go", ownWithApp); len(msgs) != 0 {
		t.Errorf("своё поле Container в файле с pkg/app: ждали 0 находок, получили %v", msgs)
	}
	viaField := "package tariff\n\nimport sdkapp \"github.com/exgamer/gosdk-core/pkg/app\"\n\ntype holder struct {\n\tapp *sdkapp.App\n}\n\ntype wrapper struct {\n\t*sdkapp.App\n}\n\nfunc (h holder) c(w wrapper) (any, any) {\n\treturn h.app.Container, w.App.Container\n}\n"
	if msgs := check(t, "internal/app/bootstrap/billing/tariff/handlers_factory.go", viaField); len(msgs) != 2 {
		t.Errorf("контейнер через поле и встроенный *app.App: ждали 2 находки, получили %v", msgs)
	}
}

func TestLanguageOnlyWithoutSDK(t *testing.T) {
	for _, c := range []struct{ rel, code string }{
		{"internal/domains/billing/tariff/ports.go", "package tariff\n"},
		{"internal/domains/billing/tariff/service.go", "package tariff\n\nconst zzLimit = 1\n"},
		{"internal/entrypoints/admin/http/billing/tariff/request.go", "package tariff\n\ntype zz struct {\n\tName string `validate:\"required\"`\n}\n"},
	} {
		if msgs := checkMode(t, "", c.rel, c.code); len(msgs) != 0 {
			t.Errorf("%s: правило gosdk без -sdk, получили %v", c.rel, msgs)
		}
	}
	msgs := checkMode(t, "", "internal/domains/billing/tariff/zz.go", "package tariff\n\n// R15: тариф без цены\nvar zzA = 1\n")
	if len(msgs) != 1 || !strings.Contains(msgs[0], "(task-artifact-ref-in-code)") {
		t.Errorf("ссылка на артефакт без -sdk: ждали task-artifact-ref-in-code, получили %v", msgs)
	}
}

func TestFileWrongLocation(t *testing.T) {
	for rel, want := range map[string]bool{
		"internal/domains/billing/tariff/handler.go":                             true,
		"internal/workflows/billing/tariff/change_price_command.go":              true,
		"internal/entrypoints/consumer/rabbit/billing/tariff/consumer.go":        true,
		"internal/entrypoints/admin/http/billing/tariff/handler.go":              false,
		"internal/entrypoints/system/http/healthcheck/routes.go":                 false,
		"internal/domains/billing/tariff/set_default_tariff_command.go":          false,
		"internal/entrypoints/consumer/rabbit/billing/tariff/tariff_consumer.go": false,
	} {
		msgs := check(t, rel, "package x\n")
		got := len(msgs) == 1 && strings.Contains(msgs[0], "(file-wrong-location)")
		if got != want || (!want && len(msgs) != 0) {
			t.Errorf("%s: ждали file-wrong-location=%v, получили %v", rel, want, msgs)
		}
	}
}

func TestHandlerFreeFunc(t *testing.T) {
	const rel = "internal/entrypoints/client/http/fueling/order/handler.go"
	for name, c := range map[string]struct {
		rel, code string
		want      bool
	}{
		"маппинг в handler.go":          {rel, "package order\n\nfunc clientScope(c Client) Scope {\n\treturn Scope{}\n}\n", true},
		"разбор параметра в handler.go": {rel, "package order\n\nfunc orderID(c *Ctx) int {\n\treturn 0\n}\n", true},
		"конструктор":                   {rel, "package order\n\nfunc NewHandler() *Handler {\n\treturn &Handler{}\n}\n", false},
		"метод хендлера":                {rel, "package order\n\nfunc (h *Handler) Get() {}\n", false},
		"функция в mapper.go":           {"internal/entrypoints/client/http/fueling/order/mapper.go", "package order\n\nfunc toScope(c Client) Scope {\n\treturn Scope{}\n}\n", false},
		"тест хендлера":                 {"internal/entrypoints/client/http/fueling/order/handler_test.go", "package order\n\nfunc helper() {}\n", false},
	} {
		msgs := check(t, c.rel, c.code)
		got := false
		for _, m := range msgs {
			got = got || strings.Contains(m, "(free-function-in-handler)")
		}
		if got != c.want {
			t.Errorf("%s: ждали free-function-in-handler=%v, получили %v", name, c.want, msgs)
		}
	}
}

func TestRequestMissingBounds(t *testing.T) {
	const rel = "internal/entrypoints/admin/http/billing/tariff/request.go"
	for code, want := range map[string]bool{
		"package x\n\ntype r struct {\n\tPrice uint `binding:\"required,gt=0\"`\n}\n":      true,
		"package x\n\ntype r struct {\n\tName string `binding:\"required\"`\n}\n":          true,
		"package x\n\ntype r struct {\n\tParkingID uint `binding:\"required\"`\n}\n":       true,
		"package x\n\ntype r struct {\n\tPrice uint `binding:\"required,lte=100\"`\n}\n":   false,
		"package x\n\ntype r struct {\n\tParkingID uint `binding:\"omitempty,gt=0\"`\n}\n": false,
		"package x\n\ntype r struct {\n\tCurrency string `binding:\"oneof=KZT RUB\"`\n}\n": false,
	} {
		msgs := check(t, rel, code)
		if got := len(msgs) == 1 && strings.Contains(msgs[0], "(request-missing-bounds)"); got != want || (!want && len(msgs) != 0) {
			t.Errorf("%q: ждали %v, получили %v", code, want, msgs)
		}
	}
}

func TestTxRules(t *testing.T) {
	const head = "package tariff\n\ntype w struct{}\n\n"
	cases := []struct{ code, tag string }{
		{head + "func (x *w) Exec() {\n\tx.aRepository.Create()\n\tx.bRepository.Update()\n}\n", "multi-write-without-transaction"},
		{head + "func (x *w) Exec() {\n\tx.cacheRepository.Invalidate()\n\tx.aRepository.Update()\n}\n", "service-side-effect-timing-wrong"},
		{head + "func (x *w) Exec() {\n\tx.txManager.Exec(nil, func() error {\n\t\treturn x.notifier.Notify()\n\t})\n}\n", "long-transaction"},
		{head + "func (x *w) Exec() {\n\tx.txManager.Exec(nil, func() error {\n\t\treturn nil\n\t})\n\tx.cacheRepository.Invalidate()\n\tx.notifier.Notify()\n}\n", ""},
	}
	for _, c := range cases {
		msgs := check(t, "internal/workflows/billing/tariff/x_workflow.go", c.code)
		if c.tag == "" && len(msgs) != 0 || c.tag != "" && (len(msgs) != 1 || !strings.Contains(msgs[0], "("+c.tag+")")) {
			t.Errorf("ждали %q, получили %v\n%s", c.tag, msgs, c.code)
		}
	}
}

// tagged — сколько находок с тегом в выводе gocheck по одному файлу
func tagged(t *testing.T, rel, code, tag string) int {
	t.Helper()
	n := 0
	for _, m := range check(t, rel, code) {
		if strings.HasSuffix(m, "("+tag+")") {
			n++
		}
	}

	return n
}

func TestErrorReporting(t *testing.T) {
	const svc = "internal/domains/billing/tariff/service.go"
	const cmd = "internal/entrypoints/console/billing/tariff/zz_command.go"
	cases := []struct {
		name, rel, code, tag string
		n                    int
	}{
		{"только лог", svc, "package x\n\nfunc f() {\n\tif err := g(); err != nil {\n\t\tlogger.Warning(ctx, err.Error())\n\t}\n}\n", "error-not-reported", 1},
		{"лог и return nil", svc, "package x\n\nfunc f() error {\n\tif err := g(); err != nil {\n\t\tlogger.Error(ctx, err.Error())\n\n\t\treturn nil\n\t}\n\n\treturn nil\n}\n", "error-not-reported", 1},
		{"лог и errorreporter", svc, "package x\n\nfunc f() {\n\tif err := g(); err != nil {\n\t\tlogger.Warning(ctx, err.Error())\n\t\terrorreporter.CaptureSoft(ctx, err, nil)\n\t}\n}\n", "error-not-reported", 0},
		{"лог и своя ошибка вместо причины", svc, "package x\n\nfunc f() error {\n\tif err := g(); err != nil {\n\t\tlogger.Error(ctx, err.Error())\n\n\t\treturn ErrBad\n\t}\n\n\treturn nil\n}\n", "error-not-reported", 1},
		{"консольная команда возвращает свою ошибку", "internal/entrypoints/console/zz/zz_command.go", "package zz\n\nvar c = Command{RunE: func(cmd *Command, _ []string) error {\n\tif err := g(); err != nil {\n\t\treturn errors.New(\"import failed\")\n\t}\n\n\treturn nil\n}}\n", "console-failure-not-reported", 0},
		{"лог и return err", svc, "package x\n\nfunc f() error {\n\tif err := g(); err != nil {\n\t\tlogger.Warning(ctx, err.Error())\n\n\t\treturn fmt.Errorf(\"g: %w\", err)\n\t}\n\n\treturn nil\n}\n", "error-not-reported", 0},
		{"свой помощник report", svc, "package x\n\nfunc (s *S) f() {\n\tif err := g(); err != nil {\n\t\ts.reportFailure(ctx, err)\n\t\tlogger.Warning(ctx, err.Error())\n\t}\n}\n", "error-not-reported", 0},
		{"Info — не находка", svc, "package x\n\nfunc f() {\n\tif err := g(); err != nil {\n\t\tlogger.Info(ctx, err.Error())\n\t}\n}\n", "error-not-reported", 0},
		{"проба healthcheck", "internal/entrypoints/system/http/healthcheck/handler.go", "package x\n\nfunc f() {\n\tif err := g(); err != nil {\n\t\tlogger.Warning(ctx, err.Error())\n\t}\n}\n", "error-not-reported", 0},
		{"консоль: вывод и return nil", cmd, "package x\n\nvar c = &cobra.Command{\n\tRunE: func(cmd *cobra.Command, _ []string) error {\n\t\tif err := g(); err != nil {\n\t\t\tcmd.PrintErrln(err)\n\n\t\t\treturn nil\n\t\t}\n\n\t\treturn nil\n\t},\n}\n", "console-failure-not-reported", 1},
		{"консоль: return err", cmd, "package x\n\nvar c = &cobra.Command{\n\tRunE: func(cmd *cobra.Command, _ []string) error {\n\t\tif err := g(); err != nil {\n\t\t\treturn err\n\t\t}\n\n\t\treturn nil\n\t},\n}\n", "console-failure-not-reported", 0},
	}
	for _, c := range cases {
		if got := tagged(t, c.rel, c.code, c.tag); got != c.n {
			t.Errorf("%s: ждали %d %s, получили %d (%v)", c.name, c.n, c.tag, got, check(t, c.rel, c.code))
		}
	}
}

func TestRepositoryQueryRules(t *testing.T) {
	const repo = "internal/infrastructure/postgres/billing/tariff/repository.go"
	const head = "package tariff\n\nimport (\n\t\"context\"\n\n\t\"gorm.io/gorm\"\n)\n\ntype Repository struct {\n\tclient *gorm.DB\n}\n\n"
	cases := []struct {
		name, rel, code, tag string
		n                    int
	}{
		{"запрос без таймаута", repo, head + "func (r *Repository) Count(ctx context.Context) (n int64) {\n\tr.client.WithContext(ctx).Count(&n)\n\n\treturn n\n}\n", "query-without-timeout", 1},
		{"запрос с таймаутом", repo, head + "func (r *Repository) Count(ctx context.Context) (n int64) {\n\tctx, cancel := context.WithTimeout(ctx, 1)\n\tdefer cancel()\n\tr.client.WithContext(ctx).Count(&n)\n\n\treturn n\n}\n", "query-without-timeout", 0},
		{"таймаут своим помощником", repo, head + "func (r *Repository) Count(ctx context.Context) (n int64) {\n\tctx, cancel := r.withTimeout(ctx)\n\tdefer cancel()\n\tr.client.WithContext(ctx).Count(&n)\n\n\treturn n\n}\n", "query-without-timeout", 0},
		{"Close — не запрос", repo, head + "func (r *Repository) Close() error {\n\tdb, _ := r.client.DB()\n\n\treturn db.Close()\n}\n", "query-without-timeout", 0},
		{"помощник без таймаута", repo, head + "func (r *Repository) count(ctx context.Context) (n int64) {\n\tr.client.WithContext(ctx).Count(&n)\n\n\treturn n\n}\n", "query-without-timeout", 0},
		{"Scopes и функция-скоуп", repo, head + "func notDeleted(db *gorm.DB) *gorm.DB {\n\treturn db.Where(\"deleted_at IS NULL\")\n}\n\nfunc (r *Repository) q() {\n\tr.client.Scopes(notDeleted)\n}\n", "query-split-into-pieces", 2},
		{"Select(\"*\") и колонки переменной", repo, head + "var cols = []string{\"id\"}\n\nfunc (r *Repository) q() {\n\tr.client.Select(\"*\")\n\tr.client.Select(cols)\n}\n", "query-split-into-pieces", 2},
		{"замыкание Paginated", repo, head + "func (r *Repository) q(h H) {\n\th.Paginated(1, func(db *gorm.DB) *gorm.DB {\n\t\treturn db.Select(\"id, name\")\n\t})\n}\n", "query-split-into-pieces", 0},
		{"map[string]any в интерфейсе репозитория", "internal/domains/billing/tariff/repository.go", "package tariff\n\ntype Repository interface {\n\tUpdate(ctx Ctx, id uint, fields map[string]any) error\n}\n", "write-array-instead-of-dto", 1},
		{"скоуп срезом id", "internal/domains/billing/tariff/dto.go", "package tariff\n\ntype Search struct {\n\tParkingScope []uint\n}\n", "scope-param-defaults-unrestricted", 1},
		{"OAuth scopes строками", "internal/domains/sso/token/dto.go", "package token\n\ntype Token struct {\n\tScopes []string\n}\n", "scope-param-defaults-unrestricted", 0},
	}
	for _, c := range cases {
		if got := tagged(t, c.rel, c.code, c.tag); got != c.n {
			t.Errorf("%s: ждали %d %s, получили %d (%v)", c.name, c.n, c.tag, got, check(t, c.rel, c.code))
		}
	}
}

func TestSDKBypass(t *testing.T) {
	const infra = "internal/infrastructure/http/partner/tariffs/repository.go"
	cases := []struct {
		name, rel, code, tag string
		n                    int
	}{
		{"http.NewRequestWithContext и DefaultClient", infra, "package tariffs\n\nimport \"net/http\"\n\nfunc f() {\n\treq, _ := http.NewRequestWithContext(ctx, http.MethodGet, \"u\", nil)\n\t_, _ = http.DefaultClient.Do(req)\n}\n", "sdk-reimplemented", 2},
		{"gin.New и ListenAndServe", "internal/app/kernel/zz/kernel.go", "package zz\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc f() {\n\te := gin.New()\n\t_ = srv.ListenAndServe()\n\t_ = e\n}\n", "sdk-reimplemented", 2},
		{"pkg/ — свой клиент", "pkg/oidc/client.go", "package oidc\n\nimport \"net/http\"\n\nfunc f() {\n\t_, _ = http.NewRequest(\"GET\", \"u\", nil)\n}\n", "sdk-reimplemented", 0},
		{"amqp.Dial", "internal/app/bootstrap/billing/tariff/module.go", "package tariff\n\nimport amqp \"github.com/rabbitmq/amqp091-go\"\n\nfunc f() {\n\t_, _ = amqp.Dial(\"amqp://\")\n}\n", "rabbit-own-connection", 1},
		{"DeclareTopology в инфраструктуре", "internal/infrastructure/rabbit/billing/tariff/publisher.go", "package tariff\n\nfunc f() {\n\t_ = rabbitmq.DeclareTopology(conn, nil)\n}\n", "rabbit-topology-in-infrastructure", 1},
		{"DeclareTopology в bootstrap", "internal/app/bootstrap/billing/tariff/module.go", "package tariff\n\nfunc f() {\n\t_ = rabbitmq.DeclareTopology(conn, nil)\n}\n", "rabbit-topology-in-infrastructure", 0},
		{"msg.Ack в потребителе", "internal/entrypoints/consumer/rabbit/billing/tariff/tariff_consumer.go", "package tariff\n\nfunc (c *Consumer) Consume(msg *Message) error {\n\tmsg.Ack()\n\n\treturn nil\n}\n", "rabbit-manual-ack", 1},
		{"d.Ack(false) amqp091", "internal/entrypoints/consumer/rabbit/billing/tariff/tariff_consumer.go", "package tariff\n\nfunc f(d Delivery) {\n\t_ = d.Ack(false)\n\t_ = d.Nack(false, true)\n}\n", "rabbit-manual-ack", 2},
		{"workflow в module.go", "internal/app/bootstrap/billing/tariff/module.go", "package tariff\n\nfunc f() {\n\t_ = wf.NewCreateTariffWorkflow()\n}\n", "file-wrong-location", 1},
		{"workflow в workflows_factory.go", "internal/app/bootstrap/billing/tariff/workflows_factory.go", "package tariff\n\nfunc f() {\n\t_ = wf.NewCreateTariffWorkflow()\n}\n", "file-wrong-location", 0},
	}
	for _, c := range cases {
		if got := tagged(t, c.rel, c.code, c.tag); got != c.n {
			t.Errorf("%s: ждали %d %s, получили %d (%v)", c.name, c.n, c.tag, got, check(t, c.rel, c.code))
		}
	}
}

func TestHTTPStatusUnchecked(t *testing.T) {
	const bad = "package x\n\nfunc f(b B) bool {\n\tresp, _ := b.GetResult()\n\n\treturn resp.Result.OK\n}\n"
	const good = "package x\n\nfunc f(b B) bool {\n\tresp, _ := b.GetResult()\n\n\treturn resp.IsSuccess() && resp.Result.OK\n}\n"
	if msgs := check(t, "internal/infrastructure/http/p/x/notifier.go", bad); len(msgs) != 1 || !strings.Contains(msgs[0], "(http-status-unchecked)") {
		t.Errorf("ждали http-status-unchecked, получили %v", msgs)
	}
	if msgs := check(t, "internal/infrastructure/http/p/x/notifier.go", good); len(msgs) != 0 {
		t.Errorf("ждали 0, получили %v", msgs)
	}
}

func TestAbortWithoutResponse(t *testing.T) {
	head := "package middleware\n\nimport (\n\t\"errors\"\n\t\"net/http\"\n\n\t\"github.com/exgamer/gosdk-http-core/pkg/response\"\n\t\"github.com/gin-gonic/gin\"\n)\n\nvar _ = errors.New\nvar _ = response.ErrorResponse\nvar _ = http.StatusOK\n\n"
	const rel = "internal/entrypoints/admin/http/middleware/zz_auth.go"
	found := []struct{ name, body string }{
		{"голый Abort", "func ZzAuth(c *gin.Context) {\n\tif c.GetHeader(\"X\") == \"\" {\n\t\tc.Abort()\n\n\t\treturn\n\t}\n\tc.Next()\n}\n"},
		{"AbortWithStatus 401", "func ZzAuth() gin.HandlerFunc {\n\treturn func(ctx *gin.Context) {\n\t\tctx.AbortWithStatus(http.StatusUnauthorized)\n\t}\n}\n"},
		{"AbortWithStatus литерал 403", "func ZzAuth(c *gin.Context) {\n\tc.AbortWithStatus(403)\n}\n"},
		{"AbortWithStatus переменной", "func ZzAuth(c *gin.Context, code int) {\n\tc.AbortWithStatus(code)\n}\n"},
		{"замыкание: c объемлющей функции", "func ZzAuth(c *gin.Context) {\n\tfunc() {\n\t\tc.Abort()\n\t}()\n}\n"},
		{"ответ в другом блоке — не выше в этом", "func ZzAuth(c *gin.Context) {\n\tif c.GetHeader(\"X\") == \"\" {\n\t\tc.String(400, \"x\")\n\t}\n\tc.Abort()\n}\n"},
	}
	for _, c := range found {
		msgs := check(t, rel, head+c.body)
		if len(msgs) != 1 || !strings.HasSuffix(msgs[0], "(abort-without-response)") {
			t.Errorf("%s: ждали abort-without-response, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, rel, body string }{
		{"Abort после response", rel, "func ZzAuth(c *gin.Context) {\n\tresponse.ErrorResponse(c, errors.New(\"zz\"))\n\tc.Abort()\n}\n"},
		{"CORS preflight 204", rel, "func ZzCors(c *gin.Context) {\n\tc.AbortWithStatus(http.StatusNoContent)\n}\n"},
		{"литерал 204", rel, "func ZzCors(c *gin.Context) {\n\tc.AbortWithStatus(204)\n}\n"},
		{"Abort не у gin.Context", rel, "type zzTx struct{}\n\nfunc (zzTx) Abort() {}\n\nfunc ZzF(tx zzTx, c *gin.Context) {\n\ttx.Abort()\n\tc.Next()\n}\n"},
		{"c — *gin.Context другой функции, здесь c другого типа", rel, "type zzTx struct{}\n\nfunc (zzTx) Abort() {}\n\nfunc ZzA(c *gin.Context) {\n\tc.Next()\n}\n\nfunc ZzB(c zzTx) {\n\tc.Abort()\n}\n"},
		{"параметр замыкания затеняет c", rel, "type zzTx struct{}\n\nfunc (zzTx) Abort() {}\n\nfunc ZzA(c *gin.Context) {\n\t_ = func(c zzTx) {\n\t\tc.Abort()\n\t}\n}\n"},
		{"Abort после c.Redirect", rel, "func ZzForm(c *gin.Context) {\n\tc.Redirect(http.StatusSeeOther, \"/login\")\n\tc.Abort()\n}\n"},
		{"AbortWithStatus после c.HTML / c.String / c.Data / c.JSON", rel, "func ZzForm(c *gin.Context, k int) {\n\tswitch k {\n\tcase 1:\n\t\tc.HTML(400, \"form\", nil)\n\t\tc.AbortWithStatus(400)\n\tcase 2:\n\t\tc.String(413, \"big\")\n\t\tc.AbortWithStatus(413)\n\tcase 3:\n\t\tc.Data(400, \"text/plain\", nil)\n\t\tc.Abort()\n\tdefault:\n\t\tc.JSON(400, nil)\n\t\tc.Abort()\n\t}\n}\n"},
		{"вне точек входа", "internal/domains/billing/tariff/zz.go", "func ZzAuth(c *gin.Context) {\n\tc.Abort()\n}\n"},
		{"тест", "internal/entrypoints/admin/http/middleware/zz_auth_test.go", "func ZzAuth(c *gin.Context) {\n\tc.Abort()\n}\n"},
	}
	for _, c := range clean {
		for _, m := range check(t, c.rel, head+c.body) {
			if strings.Contains(m, "(abort-without-response)") {
				t.Errorf("%s: лишняя находка %q", c.name, m)
			}
		}
	}
}

// checkWithGoMod Находки gocheck по одному файлу в проекте с go.mod (версии SDK) и правилами gosdk (-sdk gosdk-github)
func checkWithGoMod(t *testing.T, gomod, rel, code string) []string {
	t.Helper()
	p := profiles["gosdk-github"]
	profile = &p
	t.Cleanup(func() { profile = nil })
	root := t.TempDir()
	files := map[string]string{"go.mod": gomod, rel: code}
	for name, text := range files {
		full := filepath.Join(root, name)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(full, []byte(text), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, rel) {
		msgs = append(msgs, f.msg)
	}

	return msgs
}

func sdkGoMod(dbCore, httpCore, builder string) string {
	return "module example.com/zz\n\ngo 1.22\n\nrequire (\n\tgithub.com/exgamer/gosdk-db-core " + dbCore +
		"\n\tgithub.com/exgamer/gosdk-http-core " + httpCore + "\n\tgithub.com/exgamer/gosdk-http-request-builder " + builder + "\n)\n"
}

func TestPaginatorTimeoutByDBCoreVersion(t *testing.T) {
	const code = "package tariff\n\nimport (\n\t\"time\"\n\n\t\"github.com/exgamer/gosdk-db-core/pkg/query/helpers\"\n)\n\nfunc f(h *helpers.GormPaginatedHelper[int]) {\n\th.SetTimeout(10 * time.Second)\n}\n"
	const rel = "internal/infrastructure/postgres/billing/tariff/repository.go"
	for _, c := range []struct {
		version string
		want    bool
	}{{"v1.3.1", true}, {"v1.4.0", false}, {"v1.10.2", false}} {
		msgs := checkWithGoMod(t, sdkGoMod(c.version, "v1.11.0", "v1.4.0"), rel, code)
		if got := strings.Contains(strings.Join(msgs, "\n"), "(paginator-timeout-units)"); got != c.want {
			t.Errorf("db-core %s: ждали paginator-timeout-units=%v, получили %v", c.version, c.want, msgs)
		}
	}
}

func TestCorrelationIDManual(t *testing.T) {
	const literal = "package zz\n\nfunc h(id string) map[string]string {\n\treturn map[string]string{\"Request-Id\": id, \"X-Request-Id\": id}\n}\n"
	const rel = "internal/infrastructure/http/zz/repository.go"
	for _, c := range []struct {
		name, gomod, rel string
		n                int
	}{
		{"строка Request-Id на builder v1.4.0", sdkGoMod("v1.4.0", "v1.11.0", "v1.4.0"), rel, 1},
		{"разрешено: builder старше v1.4.0", sdkGoMod("v1.3.1", "v1.10.0", "v1.3.2"), rel, 0},
		{"разрешено: тест", sdkGoMod("v1.4.0", "v1.11.0", "v1.4.0"), "internal/infrastructure/http/zz/repository_test.go", 0},
	} {
		n := 0
		for _, m := range checkWithGoMod(t, c.gomod, c.rel, literal) {
			if strings.HasSuffix(m, "(correlation-id-manual)") {
				n++
			}
		}
		if n != c.n {
			t.Errorf("%s: ждали %d correlation-id-manual, получили %d", c.name, c.n, n)
		}
	}
}

// checkSDKProject Находки gocheck (-sdk gosdk-github) по файлу rel проекта из нескольких файлов (соседи в пакете и контексте точки входа)
func checkSDKProject(t *testing.T, files map[string]string, rel string) []string {
	t.Helper()
	p := profiles["gosdk-github"]
	profile = &p
	t.Cleanup(func() { profile = nil })
	root := t.TempDir()
	for name, code := range files {
		full := filepath.Join(root, name)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(full, []byte(code), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, rel) {
		msgs = append(msgs, f.msg)
	}

	return msgs
}

func countTag(msgs []string, tag string) int {
	n := 0
	for _, m := range msgs {
		if strings.HasSuffix(m, "("+tag+")") {
			n++
		}
	}

	return n
}

const routesHead = "package zz\n\nimport (\n\t\"github.com/exgamer/gosdk-http-core/pkg/middleware\"\n\t\"github.com/exgamer/gosdk-http-core/pkg/response\"\n\t\"github.com/gin-gonic/gin\"\n)\n\nfunc view(c *gin.Context) {\n\tresponse.Success(c, nil)\n}\n\n"

func TestRouteChains(t *testing.T) {
	const rel = "internal/entrypoints/admin/http/billing/zz/routes.go"
	const sibling = "internal/entrypoints/admin/http/billing/other/routes.go"
	authed := "package other\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc SetRoutes(router *gin.Engine, adminAuth gin.HandlerFunc) {\n\tg := router.Group(\"/api/admin\")\n\tg.Use(adminAuth)\n\tg.GET(\"/x\", nil)\n}\n"
	full := routesHead + "func SetRoutes(router *gin.Engine, adminAuth gin.HandlerFunc) {\n\tservice := router.Group(\"/api\")\n\tservice.Use(middleware.LoggerMiddleware())\n\tbilling := service.Group(\"/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.Use(adminAuth)\n\tbilling.GET(\"/zz\", view)\n}\n"
	noResp := routesHead + "func SetRoutes(router *gin.Engine, adminAuth gin.HandlerFunc) {\n\tbilling := router.Group(\"/api/admin/v1/billing\", middleware.LoggerMiddleware())\n\tbilling.Use(adminAuth)\n\tbilling.GET(\"/zz\", view)\n}\n"
	noAuth := routesHead + "func SetRoutes(router *gin.Engine) {\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.GET(\"/zz\", view)\n}\n"
	ownMw := routesHead + "func SetRoutes(router *gin.Engine, locale gin.HandlerFunc) {\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.Use(locale)\n\tbilling.GET(\"/zz\", view)\n}\n"
	routeAuth := routesHead + "func SetRoutes(router *gin.Engine, adminAuth gin.HandlerFunc) {\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.GET(\"/zz\", adminAuth, view)\n}\n"
	silenced := routesHead + "func SetRoutes(router *gin.Engine) {\n\t//nolint:gocheck // public login endpoint\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.GET(\"/zz\", view)\n}\n"
	noRespImport := "package zz\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc SetRoutes(router *gin.Engine, adminAuth gin.HandlerFunc) {\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(adminAuth)\n\tbilling.GET(\"/zz\", nil)\n}\n"
	authorSibling := "package other\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc SetRoutes(router *gin.Engine, h *Handler) {\n\tg := router.Group(\"/api/admin\")\n\tg.GET(\"/x\", h.authorList)\n}\n"
	authorHandler := routesHead + "func SetRoutes(router *gin.Engine, h *Handler) {\n\tbilling := router.Group(\"/api/admin/v1/billing\")\n\tbilling.Use(middleware.FormattedResponseMiddleware())\n\tbilling.GET(\"/zz\", h.AuthCallback)\n}\n"
	kernel := "package kernel\n\nimport \"github.com/exgamer/gosdk-http-core/pkg/middleware\"\n\nvar _ = middleware.FormattedResponseMiddleware\n"
	for _, c := range []struct {
		name  string
		files map[string]string
		rel   string
		resp  int
		auth  int
	}{
		{"разрешено: полная цепочка", map[string]string{rel: full, sibling: authed}, rel, 0, 0},
		{"группа без FormattedResponseMiddleware", map[string]string{rel: noResp, sibling: authed}, rel, 1, 0},
		{"разрешено: пакет без response", map[string]string{rel: noRespImport}, rel, 0, 0},
		{"разрешено: FormattedResponseMiddleware в ядре", map[string]string{rel: noResp, "internal/app/kernel/http.go": kernel}, rel, 0, 0},
		{"разрешено: тест", map[string]string{"internal/entrypoints/admin/http/billing/zz/routes_test.go": noResp}, "internal/entrypoints/admin/http/billing/zz/routes_test.go", 0, 0},
		{"группа админки без аутентификации", map[string]string{rel: noAuth, sibling: authed}, rel, 0, 1},
		{"разрешено: аутентификации нет нигде в контексте", map[string]string{rel: noAuth}, rel, 0, 0},
		{"разрешено: своя middleware в цепочке", map[string]string{rel: ownMw, sibling: authed}, rel, 0, 0},
		{"разрешено: аутентификация на маршруте", map[string]string{rel: routeAuth, sibling: authed}, rel, 0, 0},
		{"разрешено: публичная группа с причиной", map[string]string{rel: silenced, sibling: authed}, rel, 0, 0},
		{"разрешено: обработчик authorList — не аутентификация контекста", map[string]string{rel: noAuth, sibling: authorSibling}, rel, 0, 0},
		{"обработчик AuthCallback — не middleware аутентификации", map[string]string{rel: authorHandler, sibling: authed}, rel, 0, 1},
		{"разрешено: служебный контекст", map[string]string{"internal/entrypoints/system/http/zz/routes.go": noAuth, "internal/entrypoints/system/http/other/routes.go": authed}, "internal/entrypoints/system/http/zz/routes.go", 0, 0},
	} {
		msgs := checkSDKProject(t, c.files, c.rel)
		if countTag(msgs, "response-middleware-missing") != c.resp || countTag(msgs, "missing-auth-middleware") != c.auth {
			t.Errorf("%s: ждали response-middleware-missing=%d, missing-auth-middleware=%d, получили %v", c.name, c.resp, c.auth, msgs)
		}
	}
}

func TestIsAuthMw(t *testing.T) {
	for label, want := range map[string]bool{
		"adminAuth": true, "auth.APIKey": true, "adminmiddleware.JWTAuthMiddleware": true, "SignatureAuthMiddleware": true,
		"middleware.ApiKeyMiddleware": true, "api_key": true, "OAuthMiddleware": true, "BearerTokenMiddleware": true,
		"h.authorList": false, "AuthorsMiddleware": false, "RequireAuthorizeLog": false, "middleware.LoggerMiddleware": false,
	} {
		if got := isAuthMw(label); got != want {
			t.Errorf("isAuthMw(%q) = %v, ждали %v (слова %v)", label, got, want, nameWords(label))
		}
	}
}

func TestSwaggerBodyCodes(t *testing.T) {
	const dir = "internal/entrypoints/admin/http/billing/zz/"
	const routes = "package zz\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc SetRoutes(router *gin.Engine, h *Handler, adminAuth gin.HandlerFunc) {\n\tg := router.Group(\"/api/admin\")\n\tg.Use(adminAuth)\n\tg.POST(\"/zz\", adminmiddleware.RequireJSONBodyMiddleware(), h.Create())\n\tg.GET(\"/zz\", h.Index())\n}\n"
	const groupRoutes = "package zz\n\nimport \"github.com/gin-gonic/gin\"\n\nfunc SetRoutes(router *gin.Engine, h *Handler) {\n\tg := router.Group(\"/api/admin\")\n\tg.Use(RequireJSONBodyMiddleware())\n\tg.POST(\"/zz\", h.Create())\n}\n"
	const head = "package zz\n\nimport (\n\t\"github.com/exgamer/gosdk-http-core/pkg/validators\"\n\t\"github.com/gin-gonic/gin\"\n)\n\ntype Handler struct{ svc *int }\n\n"
	create := func(failures string, validate string) string {
		return head + "// @Summary x\n" + failures + "// @Router /api/admin/zz [post]\nfunc (h *Handler) Create() gin.HandlerFunc {\n\treturn func(c *gin.Context) {\n\t\t" + validate + "\n\t}\n}\n"
	}
	const all = "// @Failure 413 {object} x\n// @Failure 415 {object} x\n// @Failure 422 {object} x\n"
	const req = "var r struct{}\n\t\t_ = validators.ValidateRequestBody(c, &r)"
	const index = "\n// @Router /api/admin/zz [get]\nfunc (h *Handler) Index() gin.HandlerFunc {\n\treturn func(c *gin.Context) { _ = h.svc }\n}\n"
	const parse = "\n// parseID ID из пути\nfunc parseID(c *gin.Context) (int, error) { return validators.GetIntQueryParam(c, \"id\") }\n"
	for _, c := range []struct {
		name   string
		routes string
		code   string
		want   int
	}{
		{"разрешено: маршрут с телом и все коды", routes, create(all, req) + index, 0},
		{"маршрут с телом без 415 и 413", routes, create("// @Failure 422 {object} x\n", req), 2},
		{"body middleware в Use группы — без 415 и 413", groupRoutes, create("// @Failure 422 {object} x\n", req), 2},
		{"валидация тела без 422", routes, create("// @Failure 413 {object} x\n// @Failure 415 {object} x\n", req), 1},
		{"id пути через функцию пакета без 422", "", create("", "_, _ = parseID(c)") + parse, 1},
		{"разрешено: GET без тела и без валидации", routes, create(all, req) + index, 0},
		{"разрешено: вызов сервиса с именем валидирующей функции — не валидация", "", create("", "_ = h.svc") + "\n// @Router /x [get]\nfunc (h *Handler) View() gin.HandlerFunc {\n\treturn func(c *gin.Context) { h.svc2.Create() }\n}\n", 0},
	} {
		files := map[string]string{dir + "handler.go": c.code}
		if c.routes != "" {
			files[dir+"routes.go"] = c.routes
		}
		msgs := checkSDKProject(t, files, dir+"handler.go")
		if countTag(msgs, "swagger-status-mismatch") != c.want {
			t.Errorf("%s: ждали swagger-status-mismatch=%d, получили %v", c.name, c.want, msgs)
		}
	}
}
