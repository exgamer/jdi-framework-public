// Rules of module gosdk-github for gocheck (-sdk gosdk-github): file names and paths, constants in a service file, validate tags
// and request bounds, paginator SetTimeout, manual correlation id, DI container, HTTP response status, transaction closures and write order, abort without an error response,
// error reporting, query timeout and whole query, column maps, scope slices, SDK bypass (HTTP, server, RabbitMQ), route group chains
// (response middleware, auth), Swagger 413/415/422 of a body route and validation. The file is part of the module profile (lint/profile.py, GOCHECK): the go module
// engine (modules/go/lint/engine.py) builds it together with its gocheck into one package; rules register in init().
package main

import (
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"strconv"
	"strings"
	"unicode"
)

func init() {
	profiles["gosdk-github"] = profileRules{fileName: gosdkFileName, file: gosdkFile}
}

// Имена файлов — каталог тегов modules/gosdk-github/review-tags.md.
var genericInterfaceFiles = map[string]bool{"ports.go": true, "interfaces.go": true, "dependencies.go": true}

// Единицы времени: SetTimeout пагинатора SDK до gosdk-db-core v1.4.0 принимает число секунд и сам умножает на time.Second
// (с v1.4.0 — настоящий Duration).
var timeUnits = map[string]bool{"Nanosecond": true, "Microsecond": true, "Millisecond": true, "Second": true, "Minute": true, "Hour": true}

const paginatorPkg = "gosdk-db-core/pkg/query/helpers"

// Сквозной id корреляции: request-builder ≥ v1.4.0 сам ставит X-Correlation-Id из ctx — ручной "Request-Id" в заголовках не нужен.
// constants.RequestIdHeaderName и HttpInfo.RequestId (http-core ≥ v1.11.0, Deprecated:) ловит staticcheck SA1019 (deprecated-api).
const correlationMsg = "manual Request-Id header — the builder sets X-Correlation-Id from ctx itself, the id in code — CorrelationID(ctx) of gosdk-core (correlation-id-manual)"

// Контейнер DI SDK: пакеты gosdk-*/pkg/di и поле Container у *app.App (gosdk-*/pkg/app).
var diPkg = regexp.MustCompile(`/gosdk-[a-z-]+/pkg/di$`)
var appPkg = regexp.MustCompile(`/gosdk-[a-z-]+/pkg/app$`)

const diMsg = "DI container outside the assembly — only internal/app/kernel/, internal/app/app.go, internal/console/app.go, module.go of bootstrap modules; here the dependency comes as an argument (di-resolve-in-business-code)"

// gosdkFileName — файл назван общим термином (по абстракции — правило движка, abstractionFileName).
func gosdkFileName(rel, base string) []finding {
	var out []finding
	at := token.Position{Filename: rel, Line: 1, Column: 1}
	if genericInterfaceFiles[base] {
		out = append(out, finding{at, fmt.Sprintf("file %s is a generic term — name it after what it declares (repository.go, publisher.go; in a domain module — the group file) (interface-file-generic-name)", base)})
	}

	return out
}

// Ожидаемые пути файлов по имени (review-checks.md модуля, «File location»; structure.md): имя → путь от корня проекта.
// Файл вне internal/, тесты и тестовая обвязка не проверяются; тип по имени неоднозначен — правила нет (остаток агенту).
var fileLocations = []struct {
	name *regexp.Regexp
	path *regexp.Regexp
	want string
}{
	{regexp.MustCompile(`^(entity|service)\.go$`), regexp.MustCompile(`^internal/domains/[^/]+/[^/]+/`), "internal/domains/{domain}/{module}/"},
	{regexp.MustCompile(`_workflow\.go$`), regexp.MustCompile(`^internal/workflows/[^/]+/[^/]+/`), "internal/workflows/{domain}/{module}/"},
	{regexp.MustCompile(`^(handler|routes|request)\.go$`), regexp.MustCompile(`^internal/entrypoints/[^/]+/http/[^/]+/`), "internal/entrypoints/{context}/http/{domain}/{module}/ (service endpoints — internal/entrypoints/system/http/{module}/)"},
	{regexp.MustCompile(`^consumer\.go$`), regexp.MustCompile(`^$`), "{module}_consumer.go in internal/entrypoints/consumer/rabbit/{domain}/{module}/"},
	{regexp.MustCompile(`_consumer\.go$`), regexp.MustCompile(`^internal/entrypoints/consumer/rabbit/[^/]+/[^/]+/`), "internal/entrypoints/consumer/rabbit/{domain}/{module}/"},
	{regexp.MustCompile(`_ticker\.go$`), regexp.MustCompile(`^internal/entrypoints/system/ticker/[^/]+/[^/]+/`), "internal/entrypoints/system/ticker/{domain}/{module}/ ({what}_ticker.go)"},
	{regexp.MustCompile(`^(module|(repositories|services|workflows|handlers|consumers|commands)_factory)\.go$`), regexp.MustCompile(`^internal/(app|console)/bootstrap/`), "internal/app/bootstrap/{domain}/{module}/ or internal/console/bootstrap/{domain}/{module}/"},
	{regexp.MustCompile(`^model\.go$`), regexp.MustCompile(`^internal/infrastructure/`), "internal/infrastructure/{type}/{domain}/{module}/"},
	{regexp.MustCompile(`_(command|query)\.go$`), regexp.MustCompile(`^internal/(domains|entrypoints|console)/`), "a domain Command/Query — internal/domains/{domain}/{owner-module}/; a cross-domain scenario — *_workflow.go (decision G-1)"},
}

var factoryWorkflow = regexp.MustCompile(`^New\w*Workflow$`)
var bootstrapDir = regexp.MustCompile(`^internal/(app|console)/bootstrap/`)
var middlewareName = regexp.MustCompile(`^[A-Z]\w*Middleware$`)

// fileLocation — file-wrong-location: имя обязательного файла не на своём пути; функция {Name}Middleware, возвращающая
// gin.HandlerFunc, вне internal/entrypoints/{context}/http/middleware/; workflow, собранный в bootstrap не в workflows_factory.go.
func fileLocation(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/") || isTestCode(rel) || strings.HasPrefix(rel, "internal/testsupport/") {
		return nil
	}
	base := filepath.Base(rel)
	var out []finding
	if base == "handler.go" && strings.HasPrefix(rel, "internal/entrypoints/system/prometheus/") {
		out = append(out, finding{token.Position{Filename: rel, Line: 1, Column: 1}, "handler.go is not at its path — a Prometheus collector is collector.go in internal/entrypoints/system/prometheus/{domain}/{module}/ (structure.md, path table) (file-wrong-location)"})

		return out
	}
	for _, l := range fileLocations {
		if strings.HasSuffix(base, "_ticker.go") && !strings.HasPrefix(rel, "internal/entrypoints/") {
			continue // «ticker» — слово домена (price_ticker.go): путь тикера проверяется только среди точек входа
		}
		if l.name.MatchString(base) && !l.path.MatchString(rel) {
			out = append(out, finding{token.Position{Filename: rel, Line: 1, Column: 1}, fmt.Sprintf("%s is not at its path — expected %s (file-wrong-location)", base, l.want)})

			break
		}
	}
	middlewareDir := regexp.MustCompile(`^internal/entrypoints/[^/]+/http/middleware/`)
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Recv != nil || !middlewareName.MatchString(fn.Name.Name) || middlewareDir.MatchString(rel) || fn.Type.Results == nil || len(fn.Type.Results.List) != 1 {
			continue
		}
		if sel, ok := fn.Type.Results.List[0].Type.(*ast.SelectorExpr); ok && sel.Sel.Name == "HandlerFunc" {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf("middleware %s outside internal/entrypoints/{context}/http/middleware/ (file-wrong-location)", fn.Name.Name)})
		}
	}
	if bootstrapDir.MatchString(rel) && base != "workflows_factory.go" {
		ast.Inspect(file, func(n ast.Node) bool {
			if call, ok := n.(*ast.CallExpr); ok {
				if sel, ok := call.Fun.(*ast.SelectorExpr); ok && factoryWorkflow.MatchString(sel.Sel.Name) {
					out = append(out, finding{pos(call.Pos()), fmt.Sprintf("workflow %s is assembled in %s — its place is workflows_factory.go (file-wrong-location)", sel.Sel.Name, base)})
				}
			}

			return true
		})
	}

	return out
}

var boundRule = regexp.MustCompile(`(^|,)(max|lte|lt|len|oneof)=`)
var idPositive = regexp.MustCompile(`(^|,)(gt=0|gte=1|min=1)(,|$)`)
var formatBound = regexp.MustCompile(`(^|,)(uuid[345]?|ulid|datetime=[^,]+|e164|iso4217|boolean)(,|$)`)
var integerTypes = map[string]bool{"int": true, "int8": true, "int16": true, "int32": true, "int64": true,
	"uint": true, "uint8": true, "uint16": true, "uint32": true, "uint64": true, "float32": true, "float64": true}

// requestBounds — request-missing-bounds (backend architecture/rest-api.md, «Input validation»; checklist.md модуля, п. 4):
// поле запроса точки входа с тегом binding — id (`ID`, `*ID`) без gt=0, число, строка, срез без верхней границы
// (max/lte/lt/len/oneof; строка — также формат uuid/ulid/datetime). binding:"-" и поля без binding — не проверяются.
func requestBounds(field *ast.Field, tag reflect.StructTag) string {
	b, ok := tag.Lookup("binding")
	if !ok || b == "-" || len(field.Names) == 0 {
		return ""
	}
	name := field.Names[0].Name
	typ := field.Type
	if s, ok := typ.(*ast.StarExpr); ok {
		typ = s.X
	}
	kind := ""
	switch t := typ.(type) {
	case *ast.Ident:
		switch {
		case integerTypes[t.Name]:
			kind = "number"
		case t.Name == "string":
			kind = "string"
		}
	case *ast.ArrayType:
		kind = "array"
	}
	switch {
	case kind == "number" && (name == "ID" || strings.HasSuffix(name, "ID")):
		if !idPositive.MatchString(b) && !boundRule.MatchString(b) {
			return fmt.Sprintf("%s: an id without gt=0 in binding — 0 and negative must be 422 (request-missing-bounds)", name)
		}
	case kind == "number" || kind == "array":
		if !boundRule.MatchString(b) {
			return fmt.Sprintf("%s: a %s in input without an upper bound (lte=/max=/oneof=) in binding — DoS via the request body (request-missing-bounds)", name, kind)
		}
	case kind == "string":
		if !boundRule.MatchString(b) && !formatBound.MatchString(b) {
			return fmt.Sprintf("%s: a string in input without max= in binding — DoS via the request body (request-missing-bounds)", name)
		}
	}

	return ""
}

var statusCheck = map[string]bool{"IsSuccess": true, "IsClientError": true, "IsServerError": true, "StatusCode": true}

// httpStatusUnchecked — http-status-unchecked (sdk/infra/http.md): ответ GetResult() SDK-билдера, у которого читают .Result
// до проверки статуса (IsSuccess/IsClientError/IsServerError/StatusCode) в той же функции.
func httpStatusUnchecked(file *ast.File, pos func(token.Pos) token.Position) []finding {
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		resps := map[string]bool{}
		checked := map[string]token.Pos{}
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.AssignStmt:
				if len(x.Rhs) == 1 && len(x.Lhs) >= 1 {
					if call, ok := x.Rhs[0].(*ast.CallExpr); ok {
						if sel, ok := call.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "GetResult" {
							if id, ok := x.Lhs[0].(*ast.Ident); ok && id.Name != "_" {
								resps[id.Name] = true
							}
						}
					}
				}
			case *ast.SelectorExpr:
				if id, ok := x.X.(*ast.Ident); ok && resps[id.Name] && statusCheck[x.Sel.Name] {
					if _, seen := checked[id.Name]; !seen {
						checked[id.Name] = x.Pos()
					}
				}
			}

			return true
		})
		if len(resps) == 0 {
			continue
		}
		reported := map[string]bool{}
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			sel, ok := n.(*ast.SelectorExpr)
			if !ok || sel.Sel.Name != "Result" {
				return true
			}
			id, ok := sel.X.(*ast.Ident)
			if !ok || !resps[id.Name] || reported[id.Name] {
				return true
			}
			if at, ok := checked[id.Name]; !ok || at > sel.Pos() {
				reported[id.Name] = true
				out = append(out, finding{pos(sel.Pos()), fmt.Sprintf("%s.Result is read without checking the response status first (%s.IsSuccess()/IsClientError()/IsServerError()) (http-status-unchecked)", id.Name, id.Name)})
			}

			return true
		})
	}

	return out
}

var writeVerb = regexp.MustCompile(`^(Create|Update|Delete|Save|Upsert|Insert|Mark|Make|Remove|Increment|Decrement|Archive|Deactivate|Activate)`)
var cacheReset = regexp.MustCompile(`^(Invalidate|Delete|Del|Forget|Clear|Reset|Flush|Evict)`)
var sideEffectRecv = regexp.MustCompile(`(?i)(notifier|publisher|client|sender|cache|mailer|producer|gateway)$`)
var poolRecv = regexp.MustCompile(`(?i)(service|command|query|repository|workflow)$`) // поле получателя: работает на пуле, не в транзакции

// txRules — правила транзакции в workflow, Command и сервисе домена (backend patterns/transactions.md):
//   - long-transaction: в замыкании TxManager.Exec — вызов notifier/publisher/client/cache (поле получателя метода),
//     GetResult() HTTP-билдера, time.Sleep или go;
//   - tx-bypassed-by-service: в замыкании TxManager.Exec — вызов сервиса, Command, Query, репозитория или workflow из
//     поля получателя: он работает на пуле, запись идёт мимо транзакции (только репозитории из аргументов fn);
//   - multi-write-without-transaction: в методе ≥2 модифицирующих вызова репозиториев полей получателя
//     (`w.xRepository.Create…`) вне замыкания транзакции;
//   - service-side-effect-timing-wrong: сброс кеша (`w.cacheRepository.Invalidate…`) раньше записи в том же методе.
func txRules(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/workflows/") && !strings.HasPrefix(rel, "internal/domains/") {
		return nil
	}
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil || fn.Recv == nil || len(fn.Recv.List) != 1 || len(fn.Recv.List[0].Names) != 1 {
			continue
		}
		recv := fn.Recv.List[0].Names[0].Name
		field := func(e ast.Expr) string { // w.field → field
			if sel, ok := e.(*ast.SelectorExpr); ok {
				if id, ok := sel.X.(*ast.Ident); ok && id.Name == recv {
					return sel.Sel.Name
				}
			}

			return ""
		}
		var writes []token.Pos
		var firstWrite token.Pos
		var resets []*ast.CallExpr
		var walk func(n ast.Node) bool
		walk = func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.FuncLit:
				return false
			case *ast.CallExpr:
				sel, ok := x.Fun.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				f := field(sel.X)
				lf := strings.ToLower(f)
				switch {
				case sel.Sel.Name == "Exec" && (strings.Contains(lf, "txmanager") || strings.Contains(lf, "transaction")):
					if firstWrite == token.NoPos {
						firstWrite = x.Pos()
					}
					if len(x.Args) > 0 {
						if lit, ok := x.Args[len(x.Args)-1].(*ast.FuncLit); ok {
							out = append(out, txClosure(lit, field, pos)...)
						}
					}
				case strings.Contains(lf, "cache") && cacheReset.MatchString(sel.Sel.Name):
					resets = append(resets, x)
				case strings.HasSuffix(lf, "repository") && writeVerb.MatchString(sel.Sel.Name):
					writes = append(writes, x.Pos())
					if firstWrite == token.NoPos {
						firstWrite = x.Pos()
					}
				}
			}

			return true
		}
		ast.Inspect(fn.Body, walk)
		if len(writes) >= 2 {
			out = append(out, finding{pos(writes[1]), fmt.Sprintf("%s: %d modifying repository calls outside a transaction — one TxManager.Exec for all of them (multi-write-without-transaction)", fn.Name.Name, len(writes))})
		}
		for _, r := range resets {
			if firstWrite != token.NoPos && r.Pos() < firstWrite {
				out = append(out, finding{pos(r.Pos()), "cache reset before the write — a concurrent read caches the old value; reset after the write (service-side-effect-timing-wrong)"})
			}
		}
	}

	return out
}

// manualTransaction — service-transaction-not-via-manager: в слоях сервиса (infrastructure, domains, workflows,
// entrypoints) транзакция только через TxManager.Exec — `x.Transaction(fn)` и `x.Begin()` на соединении gorm — находка; миграции и
// бутстрап (internal/migrations, internal/app) — не слои сервиса.
func manualTransaction(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	layer := false
	for _, l := range []string{"internal/infrastructure/", "internal/domains/", "internal/workflows/", "internal/entrypoints/"} {
		layer = layer || strings.HasPrefix(rel, l)
	}
	if !layer {
		return nil
	}
	var out []finding
	ast.Inspect(file, func(n ast.Node) bool {
		call, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := call.Fun.(*ast.SelectorExpr)
		if !ok {
			return true
		}
		if (sel.Sel.Name == "Transaction" && len(call.Args) > 0 || sel.Sel.Name == "Begin" && len(call.Args) == 0) && gormLike(sel.X) {
			out = append(out, finding{pos(call.Pos()), fmt.Sprintf("manual %s — a transaction only via TxManager.Exec in a service, Command or workflow (service-transaction-not-via-manager)", sel.Sel.Name)})
		}

		return true
	})

	return out
}

// gormLike — получатель Begin похож на соединение gorm: client/db/DB/tx (поле или переменная) или вызов WithContext.
func gormLike(e ast.Expr) bool {
	if call, ok := e.(*ast.CallExpr); ok {
		if sel, ok := call.Fun.(*ast.SelectorExpr); ok {
			return sel.Sel.Name == "WithContext"
		}
	}
	name := lastName(e)

	return name == "client" || name == "db" || name == "DB" || name == "tx" || name == "Client"
}

// txClosure — long-transaction и tx-bypassed-by-service внутри замыкания транзакции.
func txClosure(lit *ast.FuncLit, field func(ast.Expr) string, pos func(token.Pos) token.Position) []finding {
	var out []finding
	ast.Inspect(lit.Body, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.GoStmt:
			out = append(out, finding{pos(x.Pos()), "goroutine inside a transaction — side effects go after commit (long-transaction)"})
		case *ast.CallExpr:
			sel, ok := x.Fun.(*ast.SelectorExpr)
			if !ok {
				return true
			}
			if id, ok := sel.X.(*ast.Ident); ok && id.Name == "time" && sel.Sel.Name == "Sleep" {
				out = append(out, finding{pos(x.Pos()), "time.Sleep inside a transaction (long-transaction)"})
			} else if sel.Sel.Name == "GetResult" {
				out = append(out, finding{pos(x.Pos()), "HTTP request inside a transaction — call it after commit (long-transaction)"})
			} else if f := field(sel.X); f != "" && sideEffectRecv.MatchString(f) {
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("%s.%s inside a transaction — external call, publishing or cache after commit (long-transaction)", f, sel.Sel.Name)})
			} else if f != "" && poolRecv.MatchString(f) && !strings.Contains(strings.ToLower(f), "txmanager") {
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("%s.%s inside a transaction runs on the pool — the write bypasses the transaction; only repositories from fn's arguments (tx-bypassed-by-service)", f, sel.Sel.Name)})
			}
		}

		return true
	})

	return out
}

// gosdkFile — контейнер DI в импортах (находки первыми), константы в файле Service/Command/Query (после правил ядра) и
// проверка узла: SetTimeout пагинатора, поле Container у *app.App, тег validate в точке входа.
func gosdkFile(file *ast.File, rel string, pos func(token.Pos) token.Position) (imports, decls []finding, node func(ast.Node) []finding) {
	timeName, paginator, appName := "", false, ""
	checkDI := !diAllowed(rel)
	for _, imp := range file.Imports {
		path, _ := strconv.Unquote(imp.Path.Value)
		if checkDI && diPkg.MatchString(path) {
			imports = append(imports, finding{pos(imp.Pos()), diMsg})
		}
		if appPkg.MatchString(path) {
			appName = "app"
			if imp.Name != nil {
				appName = imp.Name.Name
			}
		}
		if path == "time" {
			timeName = "time"
			if imp.Name != nil {
				timeName = imp.Name.Name
			}
		}
		if strings.HasSuffix(path, paginatorPkg) {
			paginator = paginatorSecondsOnly()
		}
	}
	headerID := !isTestCode(rel) && strings.HasPrefix(rel, "internal/") &&
		!versionLess(requiredVersion(currentRoot, "/gosdk-http-request-builder"), "v1.4.0")
	decls = append(decls, fileLocation(file, rel, pos)...)
	if !isTestCode(rel) {
		decls = append(decls, httpStatusUnchecked(file, pos)...)
		decls = append(decls, txRules(file, rel, pos)...)
		decls = append(decls, handlerFreeFuncs(file, rel, pos)...)
		decls = append(decls, abortWithoutResponse(file, rel, pos)...)
		decls = append(decls, manualTransaction(file, rel, pos)...)
		decls = append(decls, errorReporting(file, rel, pos)...)
		decls = append(decls, queryWithoutTimeout(file, rel, pos)...)
		decls = append(decls, querySplit(file, rel, pos)...)
		decls = append(decls, columnMap(file, rel, pos)...)
		decls = append(decls, scopeSlice(file, rel, pos)...)
		decls = append(decls, sdkBypass(file, rel, pos)...)
		decls = append(decls, routeChains(file, rel, pos)...)
		decls = append(decls, swaggerBodyCodes(file, rel, pos)...)
	}
	if isModuleConstFile(rel) {
		for _, decl := range file.Decls {
			if g, ok := decl.(*ast.GenDecl); ok && g.Tok == token.CONST {
				decls = append(decls, finding{pos(g.Pos()), "package constant outside enum.go — move it to the package enum.go; an operational setting (page size, concurrency) — a config field (constants-in-service-file)"})
			}
		}
	}
	entrypoint := strings.Contains("/"+rel, "/internal/entrypoints/")
	var appVars map[string]bool
	if checkDI && appName != "" {
		appVars = appTypedNames(file, appName)
	}
	node = func(n ast.Node) []finding {
		switch x := n.(type) {
		case *ast.CallExpr:
			if paginator && timeName != "" && isSetTimeoutWithUnit(x, timeName) {
				return []finding{{pos(x.Pos()), "paginator SetTimeout takes seconds as a number (SetTimeout(10)) before gosdk-db-core v1.4.0: the helper multiplies by time.Second itself (paginator-timeout-units)"}}
			}
		case *ast.BasicLit:
			if headerID && x.Kind == token.STRING && strings.EqualFold(strings.Trim(x.Value, "`\""), "Request-Id") {
				return []finding{{pos(x.Pos()), correlationMsg}}
			}
		case *ast.SelectorExpr:
			if x.Sel.Name == "Container" && appVars[lastName(x.X)] {
				return []finding{{pos(x.Sel.Pos()), diMsg}}
			}
		case *ast.Field:
			if entrypoint && x.Tag != nil {
				tag, err := strconv.Unquote(x.Tag.Value)
				if err == nil {
					if msg := validateTag(reflect.StructTag(tag)); msg != "" {
						return []finding{{pos(x.Tag.Pos()), msg}}
					}
					if msg := requestBounds(x, reflect.StructTag(tag)); msg != "" && !isTestCode(rel) {
						return []finding{{pos(x.Tag.Pos()), msg}}
					}
				}
			}
		}

		return nil
	}

	return imports, decls, node
}

// isModuleConstFile — a file of a domain, workflow, infrastructure, entrypoint, console or testsupport package where package constants are not declared:
// they go to the package enum.go (conventions.md item 13), not to dto.go, entity.go, a validator, repository.go or mapper.go
func isModuleConstFile(rel string) bool {
	base := filepath.Base(rel)
	if strings.HasSuffix(base, "_test.go") || base == "enum.go" || strings.HasSuffix(base, "_enum.go") {
		return false
	}

	for _, layer := range []string{"/internal/domains/", "/internal/workflows/", "/internal/infrastructure/", "/internal/entrypoints/",
		"/internal/console/", "/internal/testsupport/"} {
		if strings.Contains("/"+rel, layer) {
			return true
		}
	}

	return false
}

// diAllowed: контейнер DI — только в сборке (structure.md модуля, «Bootstrap / Application Layer»): ядра
// internal/app/kernel/, сборка приложения internal/app/app.go и консольного internal/console/app.go, module.go модулей
// bootstrap, серверных и консольных. Тесты и тестовая обвязка (tests/, internal/testsupport/) не проверяются.
func diAllowed(rel string) bool {
	p := "/" + rel
	switch {
	case strings.HasSuffix(p, "_test.go"), strings.Contains(p, "/tests/"), strings.Contains(p, "/internal/testsupport/"):
		return true
	case strings.Contains(p, "/internal/app/kernel/"), strings.HasSuffix(p, "/internal/app/app.go"), strings.HasSuffix(p, "/internal/console/app.go"):
		return true
	}

	return filepath.Base(p) == "module.go" && (strings.Contains(p, "/internal/app/bootstrap/") || strings.Contains(p, "/internal/console/bootstrap/"))
}

// appTypedNames — имена параметров, переменных и полей файла с типом app.App или *app.App (alias — имя импорта
// gosdk-*/pkg/app); встроенное поле — под именем App. Переменная без объявленного типа (a := app.New()) не видна.
func appTypedNames(file *ast.File, alias string) map[string]bool {
	isApp := func(e ast.Expr) bool {
		if s, ok := e.(*ast.StarExpr); ok {
			e = s.X
		}
		sel, ok := e.(*ast.SelectorExpr)
		if !ok || sel.Sel.Name != "App" {
			return false
		}
		id, ok := sel.X.(*ast.Ident)

		return ok && id.Name == alias
	}
	names := map[string]bool{}
	ast.Inspect(file, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.Field:
			if isApp(x.Type) {
				if len(x.Names) == 0 {
					names["App"] = true
				}
				for _, id := range x.Names {
					names[id.Name] = true
				}
			}
		case *ast.ValueSpec:
			if x.Type != nil && isApp(x.Type) {
				for _, id := range x.Names {
					names[id.Name] = true
				}
			}
		}

		return true
	})

	return names
}

// lastName — имя в конце выражения: a → a, m.app → app, appInstance.App → App.
func lastName(e ast.Expr) string {
	switch x := e.(type) {
	case *ast.Ident:
		return x.Name
	case *ast.SelectorExpr:
		return x.Sel.Name
	case *ast.ParenExpr:
		return lastName(x.X)
	}

	return ""
}

// validateTag: тег validate валидатор gin в SDK не читает (SetTagName("binding")). Совпадает с binding — мёртвый, но
// не ошибка; нет binding или правила другие — правила из validate не проверяются.
func validateTag(tag reflect.StructTag) string {
	v, ok := tag.Lookup("validate")
	if !ok {
		return ""
	}
	b, hasBinding := tag.Lookup("binding")
	switch {
	case !hasBinding:
		return "the SDK gin validator does not read the validate tag and there is no binding — rules are not checked; move them to binding:\"…\" (validate-tag-ignored)"
	case b != v:
		return fmt.Sprintf("validate:%q and binding:%q differ — only binding is checked (validate-tag-ignored)", v, b)
	}

	return ""
}

// paginatorSecondsOnly — SetTimeout пагинатора умножает аргумент на time.Second только до gosdk-db-core v1.4.0 (с v1.4.0 —
// настоящий Duration, число меньше миллисекунды — секунды); версии нет в go.mod — правило действует.
func paginatorSecondsOnly() bool {
	v := requiredVersion(currentRoot, "/gosdk-db-core")

	return v == "" || versionLess(v, "v1.4.0")
}

func isSetTimeoutWithUnit(call *ast.CallExpr, timeName string) bool {
	sel, ok := call.Fun.(*ast.SelectorExpr)
	if !ok || sel.Sel.Name != "SetTimeout" || len(call.Args) != 1 {
		return false
	}

	return hasUnit(call.Args[0], timeName)
}

func hasUnit(e ast.Expr, timeName string) bool {
	switch x := e.(type) {
	case *ast.ParenExpr:
		return hasUnit(x.X, timeName)
	case *ast.BinaryExpr:
		return hasUnit(x.X, timeName) || hasUnit(x.Y, timeName)
	case *ast.SelectorExpr:
		id, ok := x.X.(*ast.Ident)

		return ok && id.Name == timeName && timeUnits[x.Sel.Name]
	}

	return false
}

// handlerFreeFuncs — свободные функции в handler.go точки входа (structure.md, «Order in a handler»): в файле — Handler,
// его конструктор New… и эндпоинты; маппинг — в mapper.go, разбор запроса — в request.go, функция над одним типом — его метод.
func handlerFreeFuncs(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if filepath.Base(rel) != "handler.go" || !strings.HasPrefix(rel, "internal/entrypoints/") {
		return nil
	}
	var out []finding
	for _, decl := range file.Decls {
		if fn, ok := decl.(*ast.FuncDecl); ok && fn.Recv == nil && !strings.HasPrefix(fn.Name.Name, "New") {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf("free function %s in handler.go — mapping goes to mapper.go, request parsing (path parameter, body) to request.go, a function over one type — its method (free-function-in-handler)", fn.Name.Name)})
		}
	}

	return out
}

// statusBelow400 — константы net/http ниже 400: AbortWithStatus с ними (CORS preflight 204) — не ошибка.
var statusBelow400 = regexp.MustCompile(`^Status(Continue|SwitchingProtocols|Processing|EarlyHints|OK|Created|Accepted|NonAuthoritativeInfo|NoContent|ResetContent|PartialContent|MultiStatus|AlreadyReported|IMUsed|MultipleChoices|MovedPermanently|Found|SeeOther|NotModified|UseProxy|TemporaryRedirect|PermanentRedirect)$`)

// ctxResponds — методы *gin.Context, пишущие ответ: Abort после них не оставляет клиента без тела.
var ctxResponds = map[string]bool{"Redirect": true, "HTML": true, "String": true, "Data": true, "JSON": true}

const abortMsg = "%s.%s without an error response — the client gets 200 success:true (http-core < v1.8.0) or the SDK's generic body; stop with response.ErrorResponse(c, err) and return (abort-without-response)"

// abortWithoutResponse — abort-without-response (sdk/entrypoint/http.md#middleware-abort): в internal/entrypoints/** и
// internal/app/** вызов c.Abort() или c.AbortWithStatus(N) у *gin.Context (N ≥ 400 или не константа ниже 400), если выше в
// том же блоке нет ответа: вызова пакета response (gosdk-http-core/pkg/response) или c.Redirect/HTML/String/Data/JSON.
// Имена *gin.Context — параметры этой функции и объемлющих (замыкание), не всего файла.
func abortWithoutResponse(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/entrypoints/") && !strings.HasPrefix(rel, "internal/app/") {
		return nil
	}
	ginName, respName := "", ""
	for _, imp := range file.Imports {
		path, _ := strconv.Unquote(imp.Path.Value)
		name := path[strings.LastIndex(path, "/")+1:]
		if imp.Name != nil {
			name = imp.Name.Name
		}
		switch {
		case path == "github.com/gin-gonic/gin":
			ginName = name
		case strings.HasSuffix(path, "/pkg/response"):
			respName = name
		}
	}
	if ginName == "" { // фрагмент без import (пример правила) — обычные имена; без gin *gin.Context не встретится
		ginName = "gin"
	}
	if respName == "" {
		respName = "response"
	}
	isCtx := func(t ast.Expr) bool {
		star, ok := t.(*ast.StarExpr)
		if !ok {
			return false
		}
		sel, ok := star.X.(*ast.SelectorExpr)

		return ok && sel.Sel.Name == "Context" && lastName(sel.X) == ginName
	}
	var out []finding
	check := func(block *ast.BlockStmt, ctxNames map[string]bool) {
		responded := false
		for _, st := range block.List {
			es, ok := st.(*ast.ExprStmt)
			if !ok {
				continue
			}
			call, ok := es.X.(*ast.CallExpr)
			if !ok {
				continue
			}
			sel, ok := call.Fun.(*ast.SelectorExpr)
			if !ok {
				continue
			}
			recv, _ := sel.X.(*ast.Ident)
			if recv == nil {
				continue
			}
			if respName != "" && recv.Name == respName || ctxNames[recv.Name] && ctxResponds[sel.Sel.Name] {
				responded = true

				continue
			}
			if responded || !ctxNames[recv.Name] {
				continue
			}
			switch {
			case sel.Sel.Name == "Abort" && len(call.Args) == 0:
			case sel.Sel.Name == "AbortWithStatus" && len(call.Args) == 1 && !statusBelow(call.Args[0]):
			default:
				continue
			}
			out = append(out, finding{pos(call.Pos()), fmt.Sprintf(abortMsg, recv.Name, sel.Sel.Name)})
		}
	}
	// имена *gin.Context — по функциям: свои параметры и параметры объемлющих (замыкание), не одноимённые из других функций
	var visit func(n ast.Node, ctxNames map[string]bool)
	visit = func(n ast.Node, ctxNames map[string]bool) {
		ast.Inspect(n, func(m ast.Node) bool {
			var ft *ast.FuncType
			var body *ast.BlockStmt
			inner := map[string]bool{}
			switch f := m.(type) {
			case *ast.FuncDecl:
				ft, body = f.Type, f.Body
			case *ast.FuncLit:
				ft, body = f.Type, f.Body
				for k, v := range ctxNames {
					inner[k] = v
				}
			case *ast.BlockStmt:
				check(f, ctxNames)

				return true
			default:
				return true
			}
			if body == nil {
				return false
			}
			if ft.Params != nil {
				for _, f := range ft.Params.List {
					for _, id := range f.Names {
						inner[id.Name] = isCtx(f.Type)
					}
				}
			}
			visit(body, inner)

			return false
		})
	}
	visit(file, map[string]bool{})

	return out
}

// statusBelow — код ответа ниже 400: целый литерал или константа net/http (http.StatusNoContent).
func statusBelow(e ast.Expr) bool {
	switch x := e.(type) {
	case *ast.BasicLit:
		n, err := strconv.Atoi(x.Value)

		return x.Kind == token.INT && err == nil && n < 400
	case *ast.SelectorExpr:
		return statusBelow400.MatchString(x.Sel.Name)
	}

	return false
}

var loggerFail = regexp.MustCompile(`^(Warning|Warn|Error)`)
var consoleOutput = regexp.MustCompile(`^(Print|Fprint)`)
var reportCall = regexp.MustCompile(`(?i)report|capture`)

// errVarOf — имя ошибки в условии `x != nil` (x оканчивается на err/Err), иначе "".
func errVarOf(cond ast.Expr) string {
	name := ""
	ast.Inspect(cond, func(n ast.Node) bool {
		if name != "" {
			return false
		}
		b, ok := n.(*ast.BinaryExpr)
		if !ok || b.Op != token.NEQ {
			return true
		}
		id, ok := b.X.(*ast.Ident)
		nilID, isNil := b.Y.(*ast.Ident)
		if ok && isNil && nilID.Name == "nil" && strings.HasSuffix(strings.ToLower(id.Name), "err") {
			name = id.Name
		}

		return name == ""
	})

	return name
}

// errorReporting — error-not-reported и console-failure-not-reported (conventions.md модуля, п. 19; checklist.md п. 21, 21a):
// блок `if err != nil {…}` в internal/ (кроме проб healthcheck) пишет ошибку в logger.Warning/Error, а ошибку не
// возвращает, не отправляет в errorreporter (или свой помощник report…/capture…), не пишет ответ пакетом response и не
// передаёт дальше (err — только в аргументах лога). В литерале RunE/Run команды cobra — тот же блок и без лога
// (вывод cmd.Print…/fmt.Fprint… — тоже только вывод): console-failure-not-reported.
func errorReporting(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/") || strings.HasPrefix(rel, "internal/entrypoints/system/http/healthcheck/") {
		return nil
	}
	var out []finding
	var visit func(n ast.Node, console bool)
	visit = func(n ast.Node, console bool) {
		ast.Inspect(n, func(m ast.Node) bool {
			switch x := m.(type) {
			case *ast.KeyValueExpr:
				if k, ok := x.Key.(*ast.Ident); ok && (k.Name == "RunE" || k.Name == "Run") {
					if lit, ok := x.Value.(*ast.FuncLit); ok {
						visit(lit.Body, true)

						return false
					}
				}
			case *ast.IfStmt:
				name := errVarOf(x.Cond)
				if name == "" {
					return true
				}
				logged, handled, returns := blockUse(x.Body, name, console)
				switch {
				case handled, console && returns: // a console command that returns an error — ConsoleKernel reports it
				case logged && returns:
					out = append(out, finding{pos(x.Pos()), fmt.Sprintf("%s goes only to the log — the returned error drops its cause: wrap it (%%w) or send it to errorreporter (error-not-reported)", name)})
				case console:
					out = append(out, finding{pos(x.Pos()), fmt.Sprintf("%s in a console command goes only to the output — return it from RunE (ConsoleKernel reports it) or errorreporter.CaptureError when the command goes on (console-failure-not-reported)", name)})
				case logged:
					out = append(out, finding{pos(x.Pos()), fmt.Sprintf("%s is only logged — not returned and not sent to errorreporter.CaptureSoft/CaptureError (error-not-reported)", name)})
				}
			}

			return true
		})
	}
	visit(file, false)

	return out
}

// blockUse — в блоке (без вложенных замыканий): logged — вызов logger.Warning/Error (в консоли — любой logger.* и вывод
// cmd.Print…/fmt.Fprint…); handled — ошибка в выражении вне вызова лога (return, присваивание, канал, аргумент), вызов
// errorreporter или помощника report…/capture…, ответ пакетом response.
func blockUse(body *ast.BlockStmt, name string, console bool) (logged, handled, returns bool) {
	isLog := func(call *ast.CallExpr) bool {
		sel, ok := call.Fun.(*ast.SelectorExpr)
		if !ok {
			return false
		}

		return lastName(sel.X) == "logger" && (console || loggerFail.MatchString(sel.Sel.Name)) || console && consoleOutput.MatchString(sel.Sel.Name)
	}
	ast.Inspect(body, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.FuncLit:
			return false
		case *ast.ReturnStmt: // returns some error value (not just nil)
			for _, r := range x.Results {
				if id, ok := r.(*ast.Ident); !ok || id.Name != "nil" {
					returns = true
				}
			}
		case *ast.CallExpr:
			if isLog(x) {
				logged = true

				return false // ошибка в аргументах лога — не передача
			}
			callee := lastName(x.Fun)
			if sel, ok := x.Fun.(*ast.SelectorExpr); ok && (lastName(sel.X) == "errorreporter" || lastName(sel.X) == "response") {
				handled = true
			}
			if reportCall.MatchString(callee) {
				handled = true
			}
		case *ast.Ident:
			if x.Name == name {
				handled = true
			}
		}

		return true
	})

	return logged, handled, returns
}

var timeoutCall = regexp.MustCompile(`(?i)timeout|deadline|^Paginated$|^NewGormPaginatedHelper`)           // own helpers (r.withTimeout) too
var clientGetter = map[string]bool{"Close": true, "DB": true, "Client": true, "Ping": true, "Stats": true} // not a query
var clientField = map[string]bool{"client": true, "Client": true, "db": true, "DB": true}

// queryWithoutTimeout — query-without-timeout (checklist.md модуля, п. 19; sdk/infra/postgres.md, sdk/infra/redis.md):
// экспортируемый метод репозитория Postgres или Redis (`internal/infrastructure/{postgres,redis}/**/repository*.go`), обращающийся к полю
// клиента получателя (`r.client`, `r.db`), без context.WithTimeout/WithDeadline и без пагинатора SDK (таймаут встроен).
func queryWithoutTimeout(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/infrastructure/postgres/") && !strings.HasPrefix(rel, "internal/infrastructure/redis/") ||
		!strings.HasPrefix(filepath.Base(rel), "repository") {
		return nil
	}
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil || fn.Recv == nil || len(fn.Recv.List) != 1 || len(fn.Recv.List[0].Names) != 1 || !fn.Name.IsExported() {
			continue // неэкспортируемый помощник получает ctx с таймаутом от метода
		}
		if clientGetter[fn.Name.Name] {
			continue
		}
		recv := fn.Recv.List[0].Names[0].Name
		uses, timed := false, false
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.SelectorExpr:
				if id, ok := x.X.(*ast.Ident); ok && id.Name == recv && clientField[x.Sel.Name] {
					uses = true
				}
			case *ast.CallExpr:
				if timeoutCall.MatchString(lastName(x.Fun)) {
					timed = true
				}
			}

			return true
		})
		if uses && !timed {
			out = append(out, finding{pos(fn.Name.Pos()), fmt.Sprintf("%s queries the client without a timeout — ctx, cancel := context.WithTimeout(ctx, …) and defer cancel() (query-without-timeout)", fn.Name.Name)})
		}
	}

	return out
}

// querySplit — query-split-into-pieces (conventions.md модуля, п. 15a): в internal/infrastructure/** — Scopes(…), функция
// с результатом *gorm.DB или func(*gorm.DB) *gorm.DB (кусок запроса, общее начало), Select("*"), Select(переменная).
// Литерал func(*gorm.DB) *gorm.DB аргументом (замыкание Paginated) — не находка.
func querySplit(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/infrastructure/") {
		return nil
	}
	gormName := ""
	for name, path := range imports(file) {
		if path == "gorm.io/gorm" {
			gormName = name
		}
	}
	if gormName == "" {
		return nil
	}
	isDB := func(e ast.Expr) bool {
		star, ok := e.(*ast.StarExpr)
		if !ok {
			return false
		}
		sel, ok := star.X.(*ast.SelectorExpr)

		return ok && sel.Sel.Name == "DB" && lastName(sel.X) == gormName
	}
	isScope := func(e ast.Expr) bool {
		ft, ok := e.(*ast.FuncType)

		return ok && ft.Results != nil && len(ft.Results.List) == 1 && isDB(ft.Results.List[0].Type)
	}
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Type.Results == nil || len(fn.Type.Results.List) != 1 {
			continue
		}
		if r := fn.Type.Results.List[0].Type; isDB(r) || isScope(r) {
			out = append(out, finding{pos(fn.Name.Pos()), fmt.Sprintf("%s returns a query piece — the query is written whole in the repository method (query-split-into-pieces)", fn.Name.Name)})
		}
	}
	ast.Inspect(file, func(n ast.Node) bool {
		call, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := call.Fun.(*ast.SelectorExpr)
		if !ok || len(call.Args) == 0 {
			return true
		}
		switch sel.Sel.Name {
		case "Scopes":
			out = append(out, finding{pos(call.Pos()), "Scopes(…) — conditions are written in the query itself, not in scope functions (query-split-into-pieces)"})
		case "Select":
			switch a := call.Args[0].(type) {
			case *ast.BasicLit:
				if a.Value == `"*"` {
					out = append(out, finding{pos(call.Pos()), `Select("*") — without Select GORM selects the model columns (query-split-into-pieces)`})
				}
			case *ast.Ident, *ast.SelectorExpr:
				out = append(out, finding{pos(call.Pos()), "Select with a column list in a variable — the columns as a string in the query (query-split-into-pieces)"})
			}
		}

		return true
	})

	return out
}

// columnMap — write-array-instead-of-dto (checklist.md модуля, п. 9): параметр метода интерфейса в
// internal/domains/**/repository.go с типом map[string]any / map[string]interface{} — колонки вместо DTO Patch.
func columnMap(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/domains/") || filepath.Base(rel) != "repository.go" {
		return nil
	}
	var out []finding
	ast.Inspect(file, func(n ast.Node) bool {
		it, ok := n.(*ast.InterfaceType)
		if !ok {
			return true
		}
		for _, m := range it.Methods.List {
			ft, ok := m.Type.(*ast.FuncType)
			if !ok || len(m.Names) == 0 {
				continue
			}
			for _, p := range ft.Params.List {
				mt, ok := p.Type.(*ast.MapType)
				if !ok || !isAnyType(mt.Value) {
					continue
				}
				if k, ok := mt.Key.(*ast.Ident); ok && k.Name == "string" {
					out = append(out, finding{pos(p.Pos()), fmt.Sprintf("%s takes map[string]any — a write goes as a DTO (Patch) mapped to columns in the infrastructure (write-array-instead-of-dto)", m.Names[0].Name)})
				}
			}
		}

		return true
	})

	return out
}

func isAnyType(e ast.Expr) bool {
	if id, ok := e.(*ast.Ident); ok {
		return id.Name == "any"
	}
	it, ok := e.(*ast.InterfaceType)

	return ok && len(it.Methods.List) == 0
}

// scopeSlice — scope-param-defaults-unrestricted (conventions.md модуля, п. 7a): в internal/{domains,workflows}/** поле
// структуры или параметр с «scope» в имени и типом — срезом целых id (`[]uint` с nil = «все») — нужен тип {Owner}Scope с явным All.
func scopeSlice(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/domains/") && !strings.HasPrefix(rel, "internal/workflows/") {
		return nil
	}
	var out []finding
	ast.Inspect(file, func(n ast.Node) bool {
		f, ok := n.(*ast.Field)
		if !ok {
			return true
		}
		arr, ok := f.Type.(*ast.ArrayType)
		if !ok {
			return true
		}
		if el, ok := arr.Elt.(*ast.Ident); !ok || !integerTypes[el.Name] || strings.HasPrefix(el.Name, "float") {
			return true // OAuth scopes []string — не скоуп владельца
		}
		for _, id := range f.Names {
			if strings.Contains(strings.ToLower(id.Name), "scope") {
				out = append(out, finding{pos(id.Pos()), fmt.Sprintf("%s: an owner scope as a slice — nil reads as «all»; a {Owner}Scope type with explicit All (scope-param-defaults-unrestricted)", id.Name)})
			}
		}

		return true
	})

	return out
}

var httpDirect = map[string]bool{"Get": true, "Post": true, "PostForm": true, "Head": true, "NewRequest": true, "NewRequestWithContext": true}
var amqpDial = regexp.MustCompile(`^Dial\w*$`)

// sdkBypass — в internal/** (кроме тестов): исходящий HTTP мимо gosdk-http-request-builder (http.Get/Post/NewRequest…,
// http.DefaultClient), свой HTTP-сервер мимо HttpKernel (gin.New/Default, ListenAndServe) — sdk-reimplemented; своё
// соединение amqp.Dial — rabbit-own-connection; DeclareTopology в internal/infrastructure/ — rabbit-topology-in-infrastructure;
// msg.Ack()/Nack() в точке входа — rabbit-manual-ack (ACK/NACK — по результату Consume).
func sdkBypass(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/") {
		return nil
	}
	httpName, ginName, amqpName := "", "", ""
	for name, path := range imports(file) {
		switch path {
		case "net/http":
			httpName = name
		case "github.com/gin-gonic/gin":
			ginName = name
		case "github.com/rabbitmq/amqp091-go", "github.com/streadway/amqp":
			amqpName = name
		}
	}
	var out []finding
	ast.Inspect(file, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.SelectorExpr:
			if httpName != "" && x.Sel.Name == "DefaultClient" && lastName(x.X) == httpName {
				out = append(out, finding{pos(x.Pos()), "http.DefaultClient — outgoing HTTP only via gosdk-http-request-builder (sdk-reimplemented)"})
			}
		case *ast.CallExpr:
			sel, ok := x.Fun.(*ast.SelectorExpr)
			if !ok {
				return true
			}
			pkg := ""
			if id, ok := sel.X.(*ast.Ident); ok {
				pkg = id.Name
			}
			name := sel.Sel.Name
			switch {
			case pkg != "" && pkg == httpName && httpDirect[name]:
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("http.%s — outgoing HTTP only via gosdk-http-request-builder (sdk-reimplemented)", name)})
			case pkg != "" && pkg == ginName && (name == "New" || name == "Default"):
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("gin.%s — the HTTP server only through the SDK HttpKernel (sdk-reimplemented)", name)})
			case name == "ListenAndServe" || name == "ListenAndServeTLS":
				out = append(out, finding{pos(x.Pos()), name + " — the HTTP server only through the SDK HttpKernel (sdk-reimplemented)"})
			case pkg != "" && pkg == amqpName && amqpDial.MatchString(name):
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("amqp.%s — an own connection bypasses the kernel; rabbitDI.GetRabbitConnection (rabbit-own-connection)", name)})
			case name == "DeclareTopology" && strings.HasPrefix(rel, "internal/infrastructure/"):
				out = append(out, finding{pos(x.Pos()), "DeclareTopology in the infrastructure — one-time startup setup goes to bootstrap next to its caller (rabbit-topology-in-infrastructure)"})
			case (name == "Ack" || name == "Nack") && boolArgs(x.Args) && strings.HasPrefix(rel, "internal/entrypoints/"):
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf("explicit %s() — the consumer returns nil (ACK) or an error (NACK) (rabbit-manual-ack)", name)})
			}
		}

		return true
	})

	return out
}

// boolArgs — аргументы вызова только литералы true/false или их нет: msg.Ack() SDK и d.Ack(false)/d.Nack(false, true) amqp091.
func boolArgs(args []ast.Expr) bool {
	for _, a := range args {
		if id, ok := a.(*ast.Ident); !ok || id.Name != "true" && id.Name != "false" {
			return false
		}
	}

	return true
}

// Цепочка middleware групп маршрутов в routes.go точки входа (sdk/entrypoint/http.md, «routes.go»).
const sdkMiddlewarePkg = "/gosdk-http-core/pkg/middleware"
const sdkResponsePkg = "/gosdk-http-core/pkg/response"

// authTokens — слова имени middleware аутентификации (параметр adminAuth, auth.APIKey, JWTAuthMiddleware(…),
// SignatureAuthMiddleware(…)): целые слова camelCase и через «_»/«.», не подстрока (authorList — не аутентификация).
var authTokens = map[string]bool{"auth": true, "authn": true, "authenticate": true, "authenticated": true, "authentication": true,
	"jwt": true, "bearer": true, "session": true, "apikey": true, "signature": true}

var authContext = regexp.MustCompile(`^internal/entrypoints/(admin|client)/`)

const responseMwMsg = "route group %s has no FormattedResponseMiddleware() in its chain, its handlers call response.* — the response body is empty; add it after the SDK stack, before auth (response-middleware-missing)"
const authMwMsg = "route group %s has no auth middleware, other groups of internal/entrypoints/%s/ have one — add it; a public route on purpose — //nolint:gocheck // <reason> on the group line (missing-auth-middleware)"

// routeGroup — группа (маршруты — routeMethods движка), созданная .Group( в функции: родитель, middleware (аргументы Group после пути и Use), аргументы маршрутов.
type routeGroup struct {
	parent  string
	created bool
	pos     token.Pos
	mws     []ast.Expr
	routes  [][]ast.Expr
}

// routeGroups — группы маршрутов одной функции по имени переменной; корень (параметр функции) — created=false.
func routeGroups(body *ast.BlockStmt) map[string]*routeGroup {
	groups := map[string]*routeGroup{}
	get := func(name string) *routeGroup {
		if groups[name] == nil {
			groups[name] = &routeGroup{}
		}

		return groups[name]
	}
	ast.Inspect(body, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.AssignStmt:
			if len(x.Lhs) != 1 || len(x.Rhs) != 1 {
				return true
			}
			id, ok := x.Lhs[0].(*ast.Ident)
			call, ok2 := x.Rhs[0].(*ast.CallExpr)
			if !ok || !ok2 {
				return true
			}
			if sel, ok := call.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "Group" {
				g := get(id.Name)
				g.created, g.pos, g.parent = true, x.Pos(), lastName(sel.X)
				if len(call.Args) > 1 {
					g.mws = append(g.mws, call.Args[1:]...)
				}
			}
		case *ast.CallExpr:
			sel, ok := x.Fun.(*ast.SelectorExpr)
			if !ok {
				return true
			}
			recv, ok := sel.X.(*ast.Ident)
			if !ok {
				return true
			}
			switch {
			case sel.Sel.Name == "Use":
				get(recv.Name).mws = append(get(recv.Name).mws, x.Args...)
			case routeMethods[sel.Sel.Name]:
				get(recv.Name).routes = append(get(recv.Name).routes, x.Args)
			}
		}

		return true
	})

	return groups
}

// chain — middleware группы и её предков в функции.
func chain(groups map[string]*routeGroup, name string) []ast.Expr {
	var out []ast.Expr
	for i := 0; name != "" && i < 16; i++ {
		g := groups[name]
		if g == nil {
			break
		}
		out = append(out, g.mws...)
		name = g.parent
	}

	return out
}

// exprLabel — имя выражения middleware: вызов — по функции, селектор — «x.Name», идентификатор — имя.
func exprLabel(e ast.Expr) string {
	switch x := e.(type) {
	case *ast.CallExpr:
		return exprLabel(x.Fun)
	case *ast.SelectorExpr:
		return exprLabel(x.X) + "." + x.Sel.Name
	case *ast.Ident:
		return x.Name
	}

	return ""
}

func anyMatch(list []ast.Expr, ok func(string) bool) bool {
	for _, e := range list {
		if ok(exprLabel(e)) {
			return true
		}
	}

	return false
}

// everyRoute — у каждого маршрута группы есть подходящая middleware (аргумент до обработчика).
func everyRoute(routes [][]ast.Expr, ok func(string) bool) bool {
	for _, args := range routes {
		if !anyMatch(routeMws(args), ok) {
			return false
		}
	}

	return true
}

func isResponseMw(label string) bool {
	return label == "FormattedResponseMiddleware" || strings.HasSuffix(label, ".FormattedResponseMiddleware")
}

func isAuthMw(label string) bool {
	words := nameWords(label)
	for i, w := range words {
		if authTokens[w] || w == "api" && i+1 < len(words) && words[i+1] == "key" {
			return true
		}
	}

	return false
}

// nameWords — слова имени в нижнем регистре: границы — не буква и не цифра, переход строчной в заглавную, конец
// аббревиатуры перед словом (JWTAuth → jwt, auth).
func nameWords(name string) []string {
	var words []string
	r := []rune(name)
	start := -1
	for i := 0; i <= len(r); i++ {
		alnum := i < len(r) && (unicode.IsLetter(r[i]) || unicode.IsDigit(r[i]))
		if start >= 0 && (!alnum || unicode.IsUpper(r[i]) && (unicode.IsLower(r[i-1]) || i+1 < len(r) && unicode.IsUpper(r[i-1]) && unicode.IsLower(r[i+1]))) {
			words = append(words, strings.ToLower(string(r[start:i])))
			start = -1
		}
		if alnum && start < 0 {
			start = i
		}
	}

	return words
}

// routeMws — middleware маршрута: аргументы регистрации без последнего (обработчик).
func routeMws(args []ast.Expr) []ast.Expr {
	if len(args) == 0 {
		return nil
	}

	return args[:len(args)-1]
}

// routeChains — в internal/entrypoints/**/routes.go (не тест): группа с маршрутами без FormattedResponseMiddleware в цепочке,
// когда пакет вызывает response.* и проект не ставит её вне routes.go — response-middleware-missing; группа admin/client
// только со стеком SDK и без middleware аутентификации, когда другая группа того же контекста её ставит — missing-auth-middleware.
func routeChains(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if filepath.Base(rel) != "routes.go" || !strings.HasPrefix(rel, "internal/entrypoints/") {
		return nil
	}
	sdkMw := ""
	for name, path := range imports(file) {
		if strings.HasSuffix(path, sdkMiddlewarePkg) {
			sdkMw = name
		}
	}
	isSDK := func(label string) bool { return sdkMw != "" && strings.HasPrefix(label, sdkMw+".") }
	ctx := ""
	if m := authContext.FindStringSubmatch(rel); m != nil {
		ctx = m[1]
	}
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		groups := routeGroups(fn.Body)
		for name, g := range groups {
			if !g.created || len(g.routes) == 0 {
				continue
			}
			mws := chain(groups, name)
			if !anyMatch(mws, isResponseMw) && !everyRoute(g.routes, isResponseMw) && packageUsesResponse(rel) && !responseMwOutsideRoutes() {
				out = append(out, finding{pos(g.pos), fmt.Sprintf(responseMwMsg, name)})
			}
			if ctx == "" || anyMatch(mws, isAuthMw) || everyRoute(g.routes, isAuthMw) || anyMatch(mws, func(l string) bool { return !isSDK(l) }) {
				continue
			}
			if contextHasAuth(ctx) {
				out = append(out, finding{pos(g.pos), fmt.Sprintf(authMwMsg, name, ctx)})
			}
		}
	}

	return out
}

var responseUseCache = map[string]bool{}

// packageUsesResponse — файл пакета rel (не тест) импортирует response SDK.
func packageUsesResponse(rel string) bool {
	dir := filepath.Join(currentRoot, filepath.Dir(rel))
	if v, ok := responseUseCache[dir]; ok {
		return v
	}
	entries, _ := os.ReadDir(dir)
	uses := false
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || strings.HasSuffix(e.Name(), "_test.go") {
			continue
		}
		f, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, e.Name()), nil, parser.ImportsOnly)
		if err != nil {
			continue
		}
		for _, path := range imports(f) {
			uses = uses || strings.HasSuffix(path, sdkResponsePkg)
		}
	}
	responseUseCache[dir] = uses

	return uses
}

var responseMwCache = map[string]bool{}

// responseMwOutsideRoutes — FormattedResponseMiddleware стоит в коде проекта вне routes.go точек входа (на всём роутере в
// ядре или модуле): цепочку группы тогда не видно из её файла — правило молчит.
func responseMwOutsideRoutes() bool {
	if v, ok := responseMwCache[currentRoot]; ok {
		return v
	}
	files, _ := goFiles(currentRoot)
	found := false
	for _, rel := range files {
		if strings.HasSuffix(rel, "_test.go") || filepath.Base(rel) == "routes.go" && strings.HasPrefix(filepath.ToSlash(rel), "internal/entrypoints/") {
			continue
		}
		if data, err := os.ReadFile(filepath.Join(currentRoot, rel)); err == nil && strings.Contains(string(data), "FormattedResponseMiddleware") {
			found = true

			break
		}
	}
	responseMwCache[currentRoot] = found

	return found
}

var contextAuthCache = map[string]bool{}

// contextHasAuth — routes.go контекста internal/entrypoints/<ctx>/ (не тест) ставит middleware аутентификации группе или маршруту.
func contextHasAuth(ctx string) bool {
	key := currentRoot + "\x00" + ctx
	if v, ok := contextAuthCache[key]; ok {
		return v
	}
	found := false
	_ = filepath.WalkDir(filepath.Join(currentRoot, "internal", "entrypoints", ctx), func(path string, d os.DirEntry, err error) error {
		if err != nil || found || d.IsDir() || d.Name() != "routes.go" {
			return nil
		}
		f, err := parser.ParseFile(token.NewFileSet(), path, nil, 0)
		if err != nil {
			return nil
		}
		for _, decl := range f.Decls {
			if fn, ok := decl.(*ast.FuncDecl); ok && fn.Body != nil {
				for _, g := range routeGroups(fn.Body) {
					found = found || anyMatch(g.mws, isAuthMw)
					for _, args := range g.routes {
						found = found || anyMatch(routeMws(args), isAuthMw)
					}
				}
			}
		}

		return nil
	})
	contextAuthCache[key] = found

	return found
}

var swagFailure = regexp.MustCompile(`@Failure\s+(\d{3})\b`)
var validationCall = regexp.MustCompile(`^(ValidateRequestBody|ValidateRequestQuery|GetIntQueryParam)$`)

const bodyCodesMsg = "%s: %s — no @Failure %s (swagger-status-mismatch)"

// swaggerBodyCodes — swagger-status-mismatch (sdk/entrypoint/http.md, «Swagger»; structure.md, «Routes with a body»): обработчик
// со swag @Router в internal/entrypoints/**/http/** (не тест) — routes.go пакета ставит его маршруту (аргумент или Use группы)
// body middleware (слова json и body в имени, RequireJSONBodyMiddleware эталона) — нужны @Failure 415 и 413; тело обработчика
// вызывает ValidateRequestBody/ValidateRequestQuery/GetIntQueryParam — прямо или через функцию пакета, которая их вызывает, — @Failure 422.
func swaggerBodyCodes(file *ast.File, rel string, pos func(token.Pos) token.Position) []finding {
	if !strings.HasPrefix(rel, "internal/entrypoints/") || !strings.Contains(rel, "/http/") {
		return nil
	}
	dir := filepath.Join(currentRoot, filepath.Dir(rel))
	body := bodyRoutes(dir)
	validating := validatingFuncs(dir)
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Doc == nil || fn.Body == nil || !swagAnyRouter.MatchString(fn.Doc.Text()) {
			continue
		}
		have := map[string]bool{}
		for _, m := range swagFailure.FindAllStringSubmatch(fn.Doc.Text(), -1) {
			have[m[1]] = true
		}
		if body[fn.Name.Name] {
			for _, code := range []string{"415", "413"} {
				if !have[code] {
					out = append(out, finding{pos(fn.Pos()), fmt.Sprintf(bodyCodesMsg, fn.Name.Name, "routes.go puts the JSON body middleware on its route", code)})
				}
			}
		}
		if !have["422"] && callsValidation(fn.Body, validating) {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf(bodyCodesMsg, fn.Name.Name, "it validates the request or the path id", "422")})
		}
	}

	return out
}

// isJSONBodyMw — middleware строгого тела: в словах имени есть json и body (RequireJSONBodyMiddleware).
func isJSONBodyMw(label string) bool {
	json, body := false, false
	for _, w := range nameWords(label) {
		json, body = json || w == "json", body || w == "body"
	}

	return json && body
}

// handlerName — имя обработчика из последнего аргумента регистрации маршрута: h.Name(), h.Name, Name.
func handlerName(e ast.Expr) string {
	if c, ok := e.(*ast.CallExpr); ok {
		e = c.Fun
	}
	switch h := e.(type) {
	case *ast.SelectorExpr:
		return h.Sel.Name
	case *ast.Ident:
		return h.Name
	}

	return ""
}

var bodyRoutesCache = map[string]map[string]bool{}

// bodyRoutes — обработчики routes.go каталога, на маршруте которых (аргумент или цепочка групп) стоит body middleware.
func bodyRoutes(dir string) map[string]bool {
	if v, ok := bodyRoutesCache[dir]; ok {
		return v
	}
	out := map[string]bool{}
	if f, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, "routes.go"), nil, 0); err == nil {
		for _, decl := range f.Decls {
			fn, ok := decl.(*ast.FuncDecl)
			if !ok || fn.Body == nil {
				continue
			}
			groups := routeGroups(fn.Body)
			for name, g := range groups {
				group := anyMatch(chain(groups, name), isJSONBodyMw)
				for _, args := range g.routes {
					if len(args) > 0 && (group || anyMatch(routeMws(args), isJSONBodyMw)) {
						out[handlerName(args[len(args)-1])] = true
					}
				}
			}
		}
	}
	bodyRoutesCache[dir] = out

	return out
}

var validatingCache = map[string]map[string]bool{}

// validatingFuncs — функции и методы пакета (не тест, не обработчик со swag @Router), тело которых вызывает ValidateRequestBody/ValidateRequestQuery/GetIntQueryParam.
func validatingFuncs(dir string) map[string]bool {
	if v, ok := validatingCache[dir]; ok {
		return v
	}
	out := map[string]bool{}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || strings.HasSuffix(e.Name(), "_test.go") {
			continue
		}
		f, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, e.Name()), nil, 0)
		if err != nil {
			continue
		}
		for _, decl := range f.Decls {
			fn, ok := decl.(*ast.FuncDecl)
			if ok && fn.Body != nil && (fn.Doc == nil || !swagAnyRouter.MatchString(fn.Doc.Text())) && callsValidation(fn.Body, nil) {
				out[fn.Name.Name] = true
			}
		}
	}
	validatingCache[dir] = out

	return out
}

// callsValidation — в теле вызов x.ValidateRequestBody/ValidateRequestQuery/GetIntQueryParam или функции (метода) из own.
func callsValidation(body *ast.BlockStmt, own map[string]bool) bool {
	found := false
	ast.Inspect(body, func(n ast.Node) bool {
		c, ok := n.(*ast.CallExpr)
		if !ok || found {
			return !found
		}
		switch f := c.Fun.(type) {
		case *ast.SelectorExpr: // own — only a direct receiver (h.parseID), not a field chain (h.service.Create)
			_, direct := f.X.(*ast.Ident)
			found = validationCall.MatchString(f.Sel.Name) || direct && own[f.Sel.Name]
		case *ast.Ident:
			found = own[f.Name]
		case *ast.IndexExpr: // validators.ValidateRequestBody[T](…)
			if s, ok := f.X.(*ast.SelectorExpr); ok {
				found = validationCall.MatchString(s.Sel.Name)
			}
		}

		return !found
	})

	return found
}
