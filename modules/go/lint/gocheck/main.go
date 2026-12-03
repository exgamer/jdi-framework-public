// Command gocheck — framework rules for Go that golangci-lint does not have: AST parsing, standard library only.
// Run by tools/lint/lint.py go (engine of module go, lint/engine.py); output — like golangci-lint: "file:line:col: message (tag)".
//
//	gocheck [-sdk <profile>] <project root> [file.go ...]   — without files: all .go files of the project (except vendor/, testdata/, hidden dirs)
//	gocheck [-sdk <profile>] <project root> -               — file list from stdin, one per line (big diff — no long command line)
//
// Without -sdk — language and core rules (task artifact references, pointer to an entity field from its method, an external
// package error unwrapped in an adapter); -sdk <profile> — plus SDK module rules: its source (GOCHECK of the profile, slot
// lint.engine of the SDK module) is built together with this package and registers rules in profiles from init(); a project
// without the SDK has no source for them.
//
// Exit code: 0 — clean (candidates «candidate — verify» allowed: the reviewer decides), 1 — findings, 2 — run error.
package main

import (
	"bytes"
	"fmt"
	"go/ast"
	"go/build"
	"go/parser"
	"go/token"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

// Ссылки на артефакты задачи (core/style.md, «Комментарии»): ID пунктов design/плана/QA (R15, AC2, T3a), раздел
// design, путь папки задач (.jdi/tasks/ и старой раскладки docs/tasks/). Путь и раздел — в любом комментарии и строке. ID в комментарии — отдельным словом: до
// него начало, пробел, «(», «,» или «/», после — конец, пробел, «)», «,», «:», «;», «/» или точка в конце фразы;
// код в обратных кавычках — ссылка на код, не на артефакт. ID в строке (данные тестов и сообщения полны кодов —
// ключи JSON, имена полей, адреса ячеек, модели) — только в позиции метки: в начале перед «:» или тире
// (t.Run("T3: …"), "R15 — …") и в скобках после пробела (" (AC2)"); сырые строки `…` (SQL, JSON, исходники) — только путь
// и раздел.
// К префиксам фреймворка добавляются префиксы, под которыми артефакты проекта в .jdi/tasks/ определяют пункты
// (E6 вызова оператора, K11 решения, ORD-13 кейса) — taskPrefixes. В тестовом коде ID — не ссылка, если тестовый код
// того же пакета держит его как фикстуру (спринт S1 заглушки, ключ задачи DEF-5) — fixtureIDs.
var artifactPrefixes = []string{"A", "L", "T", "R", "AC", "C", "Th", "RV", "RF", "N", "W", "F", "P", "Q"}

var artifactRefPath = regexp.MustCompile(`design §|(?:\.jdi|docs)/tasks/`)

// artifactRefFile — имя артефакта задачи в комментарии (и в обратных кавычках): «см. design.md»; путь каталога перед
// именем (`docs/arch/design.md`) — документ репозитория, не артефакт задачи.
var artifactRefFile = regexp.MustCompile(`(?i)(?:^|[^\w/.\\-])((?:requirements|design|plan|qa|threats|bug|review)\.md)(?:[^\w.]|\.?$)`)
var artifactRefInComment, artifactRefInString = artifactRefRegexps(artifactPrefixes)
var artifactIDExact, artifactIDInName = artifactIDRegexps(artifactPrefixes)
var backticked = regexp.MustCompile("`[^`]*`")

// Общепринятые обозначения вне артефактов задачи: форматы бумаги, уровни кеша, хранилище, сокращения.
var artifactRefAllowed = map[string]bool{"A3": true, "A4": true, "A5": true, "L1": true, "L2": true, "L3": true,
	"S3": true, "K8s": true, "I18n": true, "L10n": true}

// taskDefinition — пункт, определённый в артефакте задачи: первая ячейка строки таблицы, пункт списка или заголовок
// («| E6 |», «- **S3 Клиент…**», «### K11»); префикс — до цифр, с дефисом, если он есть (ORD-).
var taskDefinition = regexp.MustCompile(`^\s*(?:\|\s*|[-*+]\s+|#{1,6}\s+|\d+\.\s+)?(?:\*\*)?\[?([A-Z][A-Za-z]{0,3}(?:-[A-Z]+)*-?)[0-9]+[a-z]?\]?(?:\*\*)?(?:[\s|.:),]|$)`)

// artifactIDs — шаблон ID пункта: префикс, номер, необязательная буква.
func artifactIDs(prefixes []string) string {
	quoted := make([]string, len(prefixes))
	for i, p := range prefixes {
		quoted[i] = regexp.QuoteMeta(p)
	}

	return `(?:` + strings.Join(quoted, "|") + `)[0-9]+[a-z]?`
}

func artifactRefRegexps(prefixes []string) (*regexp.Regexp, *regexp.Regexp) {
	ids := artifactIDs(prefixes)

	return regexp.MustCompile(`(?:^|[\s(,/])(` + ids + `)(?:$|[\s),:;/]|\.(?:\s|$))`),
		regexp.MustCompile(`^\s*(` + ids + `)(?:\s*:|\s+[—–-]\s)|\s\((` + ids + `)[),]`)
}

// artifactIDRegexps — строка, равная ID ("S1", "DEF-5"), и ID частью имени в camelCase (sprintS1, trackerSprintS1:
// перед ID — начало, строчная буква или «_», после — конец, заглавная или «_»).
func artifactIDRegexps(prefixes []string) (*regexp.Regexp, *regexp.Regexp) {
	ids := artifactIDs(prefixes)

	return regexp.MustCompile(`^` + ids + `$`), regexp.MustCompile(`(?:^|[a-z_])(` + ids + `)(?:$|[A-Z_])`)
}

// setArtifactPrefixes — шаблоны ID пунктов под префиксы фреймворка и проекта.
func setArtifactPrefixes(prefixes []string) {
	artifactRefInComment, artifactRefInString = artifactRefRegexps(prefixes)
	artifactIDExact, artifactIDInName = artifactIDRegexps(prefixes)
}

// taskPrefixes — префиксы пунктов, определённых в .jdi/tasks/ ближайшего к root каталога вверх (сервис бывает
// вложенным репозиторием проекта); .jdi/tasks/ без .md (логи проверок у сервиса) пропускается; префикс считается,
// если под ним определены хотя бы два пункта.
func taskPrefixes(root string) []string {
	dir, err := filepath.Abs(root)
	if err != nil {
		return nil
	}
	for {
		tasks := filepath.Join(dir, ".jdi", "tasks")
		if st, err := os.Stat(tasks); err == nil && st.IsDir() {
			count, docs := map[string]int{}, 0
			_ = filepath.WalkDir(tasks, func(path string, d os.DirEntry, err error) error {
				if err != nil || d.IsDir() || !strings.HasSuffix(path, ".md") {
					return nil
				}
				docs++
				data, err := os.ReadFile(path)
				if err != nil {
					return nil
				}
				for _, line := range strings.Split(string(data), "\n") {
					if m := taskDefinition.FindStringSubmatch(line); m != nil {
						count[m[1]]++
					}
				}

				return nil
			})
			if docs == 0 {
				parent := filepath.Dir(dir)
				if parent == dir {
					return nil
				}
				dir = parent

				continue
			}
			var out []string
			for p, n := range count {
				if n >= 2 {
					out = append(out, p)
				}
			}
			sort.Strings(out)

			return out
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			return nil
		}
		dir = parent
	}
}

// profileRules — правила профиля модуля SDK (флаг -sdk <профиль>); исходник профиля регистрирует их в profiles из init().
type profileRules struct {
	// fileName — находки по имени файла, до разбора.
	fileName func(rel, base string) []finding
	// file — по разобранному файлу: находки по импортам (идут первыми), по объявлениям (после правил ядра) и проверка
	// узла при обходе AST (nil — нет).
	file func(file *ast.File, rel string, pos func(token.Pos) token.Position) (imports, decls []finding, node func(ast.Node) []finding)
}

// profiles — правила профилей, собранных в этот бинарник; profile — включённый (-sdk), nil — только язык и ядро.
var profiles = map[string]profileRules{}
var profile *profileRules

type finding struct {
	pos token.Position
	msg string
}

// candidateTags — правила-кандидаты: строка «candidate — verify», решает ревьюер по тексту правила, прогон не валит
// (как candidate в tools/lint/greps.py).
var candidateTags = []string{"(n-plus-one-query)", "(external-call-in-loop)", "(external-call-without-timeout)", "(query-split-into-pieces)", "(correlation-id-manual)", "(exported-internal-type)", "(speculative-generality)", "(workflow-single-domain)"}

// fileTags — правила об имени и месте файла: позиция находки условная (1:1), пометка gocheckSilence у начала файла их
// не гасит — пометка про текст, а не про имя файла.
var fileTags = []string{"(file-named-by-abstraction)", "(file-wrong-location)"}

func hasTag(f finding, tags []string) bool {
	for _, t := range tags {
		if strings.HasSuffix(f.msg, t) {
			return true
		}
	}

	return false
}

func isCandidate(f finding) bool {
	return hasTag(f, candidateTags)
}

func main() {
	args := os.Args[1:]
	if len(args) >= 2 && args[0] == "-sdk" {
		p, ok := profiles[args[1]]
		if !ok {
			var known []string
			for name := range profiles {
				known = append(known, name)
			}
			sort.Strings(known)
			fmt.Fprintln(os.Stderr, "gocheck: unknown -sdk "+args[1]+" (available: "+strings.Join(known, ", ")+")")
			os.Exit(2)
		}
		profile, args = &p, args[2:]
	}
	if len(args) < 1 {
		fmt.Fprintln(os.Stderr, "usage: gocheck [-sdk <profile>] <project root> [file.go ...]")
		os.Exit(2)
	}
	root := args[0]
	files := args[1:]
	if len(files) == 1 && files[0] == "-" {
		data, err := io.ReadAll(os.Stdin)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		files = nil
		for _, line := range strings.Split(string(data), "\n") {
			if line = strings.TrimRight(line, "\r"); strings.TrimSpace(line) != "" {
				files = append(files, line)
			}
		}
		if len(files) == 0 {
			fmt.Fprintln(os.Stderr, "gocheck: no files in stdin")
			os.Exit(2)
		}
	}
	if len(files) == 0 {
		var err error
		if files, err = goFiles(root); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
	}
	if extra := taskPrefixes(root); len(extra) > 0 {
		setArtifactPrefixes(append(artifactPrefixes, extra...))
	}
	var out []finding
	fset := token.NewFileSet()
	for _, rel := range files {
		out = append(out, checkFile(fset, root, rel)...)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].pos.Filename != out[j].pos.Filename {
			return out[i].pos.Filename < out[j].pos.Filename
		}

		return out[i].pos.Line < out[j].pos.Line
	})
	found, cand := 0, 0
	for _, f := range out {
		if isCandidate(f) {
			cand++
			fmt.Printf("%s:%d:%d: candidate — verify: %s\n", f.pos.Filename, f.pos.Line, f.pos.Column, f.msg)

			continue
		}
		found++
		fmt.Printf("%s:%d:%d: %s\n", f.pos.Filename, f.pos.Line, f.pos.Column, f.msg)
	}
	fmt.Printf("gocheck: files: %d; findings: %d; candidates: %d\n", len(files), found, cand)
	if found > 0 {
		os.Exit(1)
	}
}

func goFiles(root string) ([]string, error) {
	var files []string
	err := filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		name := d.Name()
		if d.IsDir() {
			if path != root && (name == "vendor" || name == "testdata" || strings.HasPrefix(name, ".")) {
				return filepath.SkipDir
			}

			return nil
		}
		if strings.HasSuffix(name, ".go") {
			rel, _ := filepath.Rel(root, path)
			files = append(files, rel)
		}

		return nil
	})

	return files, err
}

// Файлы общих объявлений по абстракции (core/style.md, «Names»), любой Go-проект.
var abstractionFiles = map[string]bool{
	"types.go": true, "const.go": true, "constants.go": true, "consts.go": true,
	"utils.go": true, "helpers.go": true, "common.go": true, "misc.go": true,
}

// abstractionFileName — файл назван по абстракции, а не по тому, что в нём объявлено.
func abstractionFileName(rel, base string) []finding {
	if !abstractionFiles[base] {
		return nil
	}

	return []finding{{token.Position{Filename: rel, Line: 1, Column: 1}, fmt.Sprintf("file %s is named after an abstraction — name it by meaning (enum.go, dto.go, entity.go) (file-named-by-abstraction)", base)}}
}

func checkFile(fset *token.FileSet, root, rel string) []finding {
	currentRoot = root
	var out []finding
	rel = filepath.ToSlash(rel)
	base := filepath.Base(rel)
	out = append(out, abstractionFileName(rel, base)...)
	if profile != nil {
		out = append(out, profile.fileName(rel, base)...)
	}
	file, err := parser.ParseFile(fset, filepath.Join(root, rel), nil, parser.SkipObjectResolution|parser.ParseComments)
	if err != nil {
		return out // синтаксис — дело компилятора и golangci-lint
	}
	pos := func(p token.Pos) token.Position {
		x := fset.Position(p)
		x.Filename = rel

		return x
	}
	var decls []finding
	var node func(ast.Node) []finding
	if profile != nil {
		var imps []finding
		imps, decls, node = profile.file(file, rel, pos)
		out = append(out, imps...)
	}
	var fixtures map[string]bool
	if isTestCode(rel) {
		fixtures = fixtureIDs(fset, root, rel)
	}
	for _, group := range file.Comments {
		for _, c := range group.List {
			if ref := artifactRef(backticked.ReplaceAllString(c.Text, "``"), artifactRefInComment, fixtures); ref != "" {
				out = append(out, finding{pos(c.Pos()), artifactRefMsg(ref)})
			} else if m := artifactRefFile.FindStringSubmatch(strings.TrimPrefix(strings.TrimPrefix(c.Text, "//"), "/*")); m != nil {
				out = append(out, finding{pos(c.Pos()), artifactRefMsg(m[1])})
			}
		}
	}
	if isDomainFile(rel) {
		out = append(out, statePointers(file, pos)...)
	}
	if isInfraFile(rel) {
		out = append(out, unwrappedErrors(file, pos, imports(file), ownNames(fset, root, rel), modulePath(root))...)
	}
	out = append(out, decls...)
	if !isTestCode(rel) {
		if filepath.Base(rel) == "mapper.go" {
			out = append(out, mapperNilChecks(file, pos)...)
		}
		if strings.HasPrefix(rel, "internal/") {
			out = append(out, goroutines(file, pos, filepath.Join(root, filepath.Dir(rel)))...)
		}
		if strings.HasPrefix(rel, "internal/domains/") {
			out = append(out, hiddenAsync(file, pos)...)
		}
		out = append(out, loopCalls(file, pos, imports(file), structFields(fset, root, rel))...)
		out = append(out, clientNoTimeout(file, pos, imports(file))...)
		out = append(out, swagger404(file, pos, filepath.Join(root, filepath.Dir(rel)))...)
		if strings.HasPrefix(rel, "internal/entrypoints/") || strings.HasPrefix(rel, "internal/infrastructure/") {
			out = append(out, exportedDTOs(fset, file, pos, root, rel)...)
		}
		out = append(out, sharedFreeFuncs(file, pos, root, rel)...)
		out = append(out, singleImplInterfaces(fset, file, pos, root, rel)...)
		if strings.HasPrefix(rel, "internal/workflows/") {
			out = append(out, workflowSingleDomain(fset, file, pos, root, rel)...)
		}
		out = append(out, crossContextImports(file, pos, modulePath(root), rel)...)
	}
	skip := map[*ast.BasicLit]bool{}
	for _, imp := range file.Imports {
		skip[imp.Path] = true
	}
	ast.Inspect(file, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.BasicLit:
			if x.Kind == token.STRING && !skip[x] {
				id := artifactRefInString
				if strings.HasPrefix(x.Value, "`") {
					id = nil
				}
				if text, err := strconv.Unquote(x.Value); err == nil {
					if ref := artifactRef(text, id, fixtures); ref != "" {
						out = append(out, finding{pos(x.Pos()), artifactRefMsg(ref)})
					}
				}
			}
		case *ast.Field:
			if x.Tag != nil {
				skip[x.Tag] = true // тег поля — не текст
			}
		case *ast.ValueSpec:
			if !isTestCode(rel) {
				out = append(out, secretLiterals(x, pos)...)
			}
		case *ast.BinaryExpr:
			if !isTestCode(rel) && (x.Op == token.EQL || x.Op == token.NEQ) && (isErrorText(x.X) || isErrorText(x.Y)) {
				out = append(out, finding{pos(x.Pos()), errorTextMsg})
			}
		case *ast.CallExpr:
			if sel, ok := x.Fun.(*ast.SelectorExpr); ok && !isTestCode(rel) && len(x.Args) > 0 && isErrorText(x.Args[0]) {
				if pkg, ok := sel.X.(*ast.Ident); ok && pkg.Name == "strings" && textCompare[sel.Sel.Name] {
					out = append(out, finding{pos(x.Pos()), errorTextMsg})
				}
			}
		}
		if node != nil {
			out = append(out, node(n)...)
		}

		return true
	})

	return unsilenced(fset, file, out)
}

// gocheckSilence — пометка «находка gocheck здесь — осознанное исключение»: `//nolint:gocheck // причина` (причина —
// слово из 3+ букв, как у `//nolint` в check-silenced). Действует на свою строку, а пометка одна на строке — на весь
// свой блок комментария и строку под ним (gofmt переносит директиву в конец doc-комментария). Без причины не
// действует — находка остаётся.
var gocheckSilence = regexp.MustCompile(`^//\s*nolint:(?:[\w-]+,)*gocheck(?:,[\w-]+)*\s*//\s*(.*)$`)
var silenceReason = regexp.MustCompile(`\p{L}{3,}`)

// unsilenced — находки вне действия пометок gocheckSilence; правила имени и места файла (fileTags) не гасятся.
func unsilenced(fset *token.FileSet, file *ast.File, found []finding) []finding {
	lines := map[int]bool{}
	for _, group := range file.Comments {
		for _, c := range group.List {
			m := gocheckSilence.FindStringSubmatch(c.Text)
			if m == nil || !silenceReason.MatchString(m[1]) {
				continue
			}
			p := fset.Position(c.Pos())
			lines[p.Line] = true
			if p.Column == firstColumn(fset, file, p) { // отдельной строкой: весь блок комментария и строка под ним
				for l := fset.Position(group.Pos()).Line; l <= fset.Position(group.End()).Line+1; l++ {
					lines[l] = true
				}
			}
		}
	}
	if len(lines) == 0 {
		return found
	}
	var out []finding
	for _, f := range found {
		if !lines[f.pos.Line] || hasTag(f, fileTags) {
			out = append(out, f)
		}
	}

	return out
}

// firstColumn — колонка первого непробельного символа строки p (пометка одна на строке — с неё строка и начинается).
func firstColumn(fset *token.FileSet, file *ast.File, p token.Position) int {
	tf := fset.File(file.Pos())
	if tf == nil {
		return 0
	}
	src, err := os.ReadFile(p.Filename)
	if err != nil {
		return 0
	}
	start := int(tf.LineStart(p.Line)) - tf.Base()
	col := 1
	if start == 0 && bytes.HasPrefix(src, []byte("\xEF\xBB\xBF")) { // BOM — 3 байта колонки, не текст
		start, col = 3, 4
	}
	for i := start; i < len(src) && (src[i] == ' ' || src[i] == '\t'); i++ {
		col++
	}

	return col
}

// isDomainFile: код пакета домена (internal/domains/**), без тестов.
func isDomainFile(rel string) bool {
	return strings.Contains("/"+rel, "/internal/domains/") && !strings.HasSuffix(rel, "_test.go")
}

const statePointerMsg = "method %s returns entity field %s as a pointer — the caller will write state bypassing transition methods; return a copy (if %[3]s.%[4]s == nil { return nil }; v := *%[3]s.%[4]s; return &v) (state-pointer-returned)"
const stateAddrMsg = "method %s returns the address of entity field %s — the caller will write state bypassing transition methods; return the value (state-pointer-returned)"

// Встроенные типы: указатель на них в поле сущности — состояние-значение (*bool, *int64), не ссылка на другой объект.
var builtinTypes = map[string]bool{
	"bool": true, "string": true, "byte": true, "rune": true, "int": true, "int8": true, "int16": true, "int32": true, "int64": true,
	"uint": true, "uint8": true, "uint16": true, "uint32": true, "uint64": true, "float32": true, "float64": true,
}

// statePointers — сущность (тип с функцией восстановления Restore<Тип> в этом же файле, modules/go/structure.md) отдаёт
// из экспортируемого метода указатель на своё неэкспортируемое поле (backend: architecture/entity.md, «Переход состояния»):
// return r.f, где f — указатель на значение (встроенный тип или тип другого пакета: *time.Time, *decimal.Decimal),
// и return &r.f у получателя-указателя. Указатель на тип этого пакета (дочерняя сущность), срезы и мапы, возврат через
// переменную, сущность без Restore<Тип> в файле — остаток агенту (lint/RULES.md модуля go).
func statePointers(file *ast.File, pos func(token.Pos) token.Position) []finding {
	restored := map[string]bool{}
	for _, decl := range file.Decls {
		if fn, ok := decl.(*ast.FuncDecl); ok && fn.Recv == nil && strings.HasPrefix(fn.Name.Name, "Restore") {
			restored[strings.TrimPrefix(fn.Name.Name, "Restore")] = true
		}
	}
	fieldsOf := map[string]map[string]bool{} // сущность → неэкспортируемые поля (true — указатель на значение)
	for _, decl := range file.Decls {
		g, ok := decl.(*ast.GenDecl)
		if !ok || g.Tok != token.TYPE {
			continue
		}
		for _, spec := range g.Specs {
			ts := spec.(*ast.TypeSpec)
			st, ok := ts.Type.(*ast.StructType)
			if !ok || !restored[ts.Name.Name] {
				continue
			}
			fields := map[string]bool{}
			for _, f := range st.Fields.List {
				for _, id := range f.Names {
					if !id.IsExported() {
						fields[id.Name] = isValuePointer(f.Type)
					}
				}
			}
			fieldsOf[ts.Name.Name] = fields
		}
	}
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Recv == nil || fn.Body == nil || !fn.Name.IsExported() || len(fn.Recv.List) != 1 || len(fn.Recv.List[0].Names) != 1 {
			continue
		}
		recv := fn.Recv.List[0].Names[0].Name
		_, ptrRecv := fn.Recv.List[0].Type.(*ast.StarExpr)
		fields, ok := fieldsOf[recvTypeName(fn.Recv.List[0].Type)]
		if !ok {
			continue
		}
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.FuncLit:
				return false // return замыкания — не результат метода
			case *ast.ReturnStmt:
				for _, r := range x.Results {
					r = ast.Unparen(r)
					addr := false
					if u, ok := r.(*ast.UnaryExpr); ok && u.Op == token.AND {
						r, addr = ast.Unparen(u.X), true
					}
					sel, ok := r.(*ast.SelectorExpr)
					if !ok {
						continue
					}
					valuePtr, own := fields[sel.Sel.Name]
					if id, ok := sel.X.(*ast.Ident); !ok || id.Name != recv || !own {
						continue
					}
					switch {
					case addr && ptrRecv: // у получателя по значению адрес — копии, состояние не записать
						out = append(out, finding{pos(x.Pos()), fmt.Sprintf(stateAddrMsg, fn.Name.Name, sel.Sel.Name)})
					case !addr && valuePtr:
						out = append(out, finding{pos(x.Pos()), fmt.Sprintf(statePointerMsg, fn.Name.Name, sel.Sel.Name, recv, sel.Sel.Name)})
					}
				}
			}

			return true
		})
	}

	return out
}

// isValuePointer: *T, где T — встроенный тип или тип другого пакета (*time.Time); указатель на тип своего пакета — ссылка
// на другую сущность или объект, не поле-значение.
func isValuePointer(e ast.Expr) bool {
	s, ok := e.(*ast.StarExpr)
	if !ok {
		return false
	}
	switch x := s.X.(type) {
	case *ast.SelectorExpr:
		return true
	case *ast.Ident:
		return builtinTypes[x.Name]
	}

	return false
}

// recvTypeName — имя типа получателя: T, *T, T[K], *T[K] → T.
func recvTypeName(e ast.Expr) string {
	if s, ok := e.(*ast.StarExpr); ok {
		e = s.X
	}
	switch x := e.(type) {
	case *ast.IndexExpr:
		e = x.X
	case *ast.IndexListExpr:
		e = x.X
	}
	if id, ok := e.(*ast.Ident); ok {
		return id.Name
	}

	return ""
}

// isInfraFile: код адаптера (internal/infrastructure/**), без тестов.
func isInfraFile(rel string) bool {
	return strings.Contains("/"+rel, "/internal/infrastructure/") && !strings.HasSuffix(rel, "_test.go")
}

const unwrappedMsg = "error from %s returned unwrapped — fmt.Errorf(\"<what was done> (id=…): %%w\", err) (error-not-wrapped)"

// Вызовы, которые сами создают или оборачивают ошибку: пакеты fmt и errors, конструкторы New*, Errorf и Error других пакетов
// (pkg/errors, status.Error gRPC), обёртки pkg/errors.
var wrapPkgs = map[string]bool{"fmt": true, "errors": true}
var wrapFuncs = map[string]bool{"Wrap": true, "Wrapf": true, "WithMessage": true, "WithMessagef": true, "WithStack": true, "Errorf": true, "Error": true}

// Вызовы, которые возвращают ошибку своего колбэка: errgroup.Wait, транзакция GORM (ошибку обернули в колбэке).
var passThrough = map[string]bool{"Wait": true, "Transaction": true}

// unwrappedErrors — адаптер возвращает техническую ошибку внешнего пакета без обёртки (modules/go/conventions.md п. 4):
// последним результатом функции с ошибкой — поле .Error (GORM: return r.db.Create(m).Error, return result.Error),
// вызов функции чужого пакета или метода, имени которого нет среди методов своего кода (return rows.Err(),
// return jwt.Parse(…)), или переменная, у которой ближайшее видимое присваивание выше дало такое значение
// (err := rows.Scan(…); return err; var err = ….Error; голый return именованного результата). Пакеты своего модуля
// (из go.mod), методы интерфейсов своего модуля и методы, функции и поля-функции пакета — свой код: ошибку обернули
// там; Wait (errgroup) и Transaction (GORM) отдают ошибку колбэка; return после if err != nil { return … } — nil. Сгенерированный файл (// Code generated … DO NOT EDIT.) не проверяется. Без типов: внешний метод с именем,
// которое есть и в своём модуле, — не находка; возврат ошибки-параметра и sentinel — тоже (остаток агенту, tools/lint/RULES.md).
func unwrappedErrors(file *ast.File, pos func(token.Pos) token.Position, imps map[string]string, own map[string]bool, module string) []finding {
	if ast.IsGenerated(file) {
		return nil
	}
	external := func(e ast.Expr) string {
		switch x := ast.Unparen(e).(type) {
		case *ast.SelectorExpr:
			if x.Sel.Name == "Error" {
				return "field .Error"
			}
		case *ast.CallExpr:
			sel, ok := ast.Unparen(x.Fun).(*ast.SelectorExpr)
			if !ok || wrapFuncs[sel.Sel.Name] || passThrough[sel.Sel.Name] || strings.HasPrefix(sel.Sel.Name, "New") {
				return ""
			}
			if id, ok := sel.X.(*ast.Ident); ok {
				if path, ok := imps[id.Name]; ok {
					if wrapPkgs[path] || module != "" && (path == module || strings.HasPrefix(path, module+"/")) {
						return ""
					}

					return id.Name + "." + sel.Sel.Name
				}
			}
			if own[sel.Sel.Name] {
				return ""
			}

			return "call ." + sel.Sel.Name
		}

		return ""
	}
	var out []finding
	check := func(ft *ast.FuncType, body *ast.BlockStmt) {
		if body == nil || ft.Results == nil || len(ft.Results.List) == 0 {
			return
		}
		lastField := ft.Results.List[len(ft.Results.List)-1]
		if id, ok := lastField.Type.(*ast.Ident); !ok || id.Name != "error" {
			return
		}
		named := ""
		if len(lastField.Names) > 0 {
			named = lastField.Names[len(lastField.Names)-1].Name
		}
		// assign — значение переменной и область, где оно видно (для := во вложенном блоке или в Init у if/for/switch —
		// этот блок или оператор, иначе — вся функция)
		type assign struct {
			at, from, to token.Pos
			rhs          ast.Expr
		}
		assigns := map[string][]assign{}
		guards := map[string][]token.Pos{} // if <имя> != nil { …; return … } — после него переменная nil
		var returns []*ast.ReturnStmt
		var stack []ast.Node
		scope := func() (token.Pos, token.Pos) {
			for i := len(stack) - 1; i >= 0; i-- {
				switch s := stack[i].(type) {
				case *ast.BlockStmt, *ast.IfStmt, *ast.ForStmt, *ast.RangeStmt, *ast.SwitchStmt, *ast.TypeSwitchStmt, *ast.CaseClause, *ast.SelectStmt, *ast.CommClause:
					return s.Pos(), s.End()
				}
			}

			return body.Pos(), body.End()
		}
		add := func(name string, at token.Pos, rhs ast.Expr, define bool) {
			from, to := body.Pos(), body.End()
			if define {
				from, to = scope()
			}
			assigns[name] = append(assigns[name], assign{at, from, to, rhs})
		}
		ast.Inspect(body, func(n ast.Node) bool {
			if n == nil {
				stack = stack[:len(stack)-1]

				return true
			}
			if _, ok := n.(*ast.FuncLit); ok {
				return false // своя функция — проверяется отдельно
			}
			switch x := n.(type) {
			case *ast.AssignStmt:
				for i, l := range x.Lhs {
					id, ok := l.(*ast.Ident)
					if !ok {
						continue
					}
					rhs := x.Rhs[0]
					if len(x.Rhs) == len(x.Lhs) {
						rhs = x.Rhs[i]
					}
					add(id.Name, x.Pos(), rhs, x.Tok == token.DEFINE)
				}
			case *ast.ValueSpec:
				for i, id := range x.Names {
					if len(x.Values) == 0 {
						continue
					}
					rhs := x.Values[0]
					if len(x.Values) == len(x.Names) {
						rhs = x.Values[i]
					}
					add(id.Name, x.Pos(), rhs, true)
				}
			case *ast.IfStmt:
				if name := nilGuard(x); name != "" {
					guards[name] = append(guards[name], x.End())
				}
			case *ast.ReturnStmt:
				returns = append(returns, x)
			}
			stack = append(stack, n)

			return true
		})
		for _, r := range returns {
			var last ast.Expr
			name := named
			if len(r.Results) > 0 {
				last = ast.Unparen(r.Results[len(r.Results)-1])
				name = ""
				if id, ok := last.(*ast.Ident); ok {
					name = id.Name
				}
			}
			what := ""
			if last != nil {
				what = external(last)
			}
			if what == "" && name != "" {
				var near ast.Expr
				nearAt := token.NoPos
				for _, a := range assigns[name] {
					if a.at < r.Pos() && a.from <= r.Pos() && r.Pos() < a.to {
						near, nearAt = a.rhs, a.at
					}
				}
				for _, g := range guards[name] {
					if nearAt < g && g <= r.Pos() {
						near = nil // ошибку уже вернули выше, здесь переменная nil
					}
				}
				if near != nil {
					what = external(near)
				}
			}
			if what != "" {
				at := r.Pos()
				if last != nil {
					at = last.Pos()
				}
				out = append(out, finding{pos(at), fmt.Sprintf(unwrappedMsg, what)})
			}
		}
	}
	ast.Inspect(file, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.FuncDecl:
			check(x.Type, x.Body)
		case *ast.FuncLit:
			check(x.Type, x.Body)
		}

		return true
	})

	return out
}

// nilGuard — имя переменной в if <имя> != nil { …; return … } без else (после него переменная nil), иначе "".
func nilGuard(s *ast.IfStmt) string {
	b, ok := s.Cond.(*ast.BinaryExpr)
	if !ok || b.Op != token.NEQ || s.Else != nil || len(s.Body.List) == 0 {
		return ""
	}
	id, ok := b.X.(*ast.Ident)
	if nilID, isNil := b.Y.(*ast.Ident); !ok || !isNil || nilID.Name != "nil" {
		return ""
	}
	if _, ok := s.Body.List[len(s.Body.List)-1].(*ast.ReturnStmt); !ok {
		return ""
	}

	return id.Name
}

// imports — имя импорта файла → путь; без псевдонима — последний элемент пути (у …/v5 — предыдущий).
func imports(file *ast.File) map[string]string {
	names := map[string]string{}
	for _, imp := range file.Imports {
		path, _ := strconv.Unquote(imp.Path.Value)
		name := path[strings.LastIndex(path, "/")+1:]
		if elems := strings.Split(path, "/"); len(elems) > 1 && versionElem.MatchString(name) {
			name = elems[len(elems)-2]
		}
		if imp.Name != nil {
			name = imp.Name.Name
		}
		names[name] = path
	}

	return names
}

var versionElem = regexp.MustCompile(`^v[0-9]+$`)

var moduleNamesCache = map[string]map[string]bool{}
var packageNamesCache = map[string]map[string]bool{}

// ownNames — имена своего кода для вызова метода: методы интерфейсов всего модуля (порт домена, соседний адаптер) и
// методы, функции и поля с типом функции пакета файла. Методы структур других пакетов модуля не берутся: имя
// вроде Err, Close, Exec у своего типа спрятало бы тот же вызов внешнего пакета.
func ownNames(fset *token.FileSet, root, rel string) map[string]bool {
	names := map[string]bool{}
	for n := range moduleInterfaceMethods(fset, root) {
		names[n] = true
	}
	for n := range packageNames(fset, root, rel) {
		names[n] = true
	}

	return names
}

// moduleInterfaceMethods — методы интерфейсов, объявленных в своём модуле (все .go проекта без тестов, vendor/, testdata/).
func moduleInterfaceMethods(fset *token.FileSet, root string) map[string]bool {
	if names, ok := moduleNamesCache[root]; ok {
		return names
	}
	names := map[string]bool{}
	files, _ := goFiles(root)
	for _, rel := range files {
		if strings.HasSuffix(rel, "_test.go") {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(root, rel), nil, parser.SkipObjectResolution)
		if err != nil || ast.IsGenerated(f) {
			continue
		}
		ast.Inspect(f, func(n ast.Node) bool {
			if x, ok := n.(*ast.InterfaceType); ok {
				for _, m := range x.Methods.List {
					for _, id := range m.Names {
						names[id.Name] = true
					}
				}
			}

			return true
		})
	}
	moduleNamesCache[root] = names

	return names
}

// packageNames — функции, методы и поля с типом функции, объявленные в пакете файла (все .go каталога, без тестов).
func packageNames(fset *token.FileSet, root, rel string) map[string]bool {
	dir := filepath.Join(root, filepath.Dir(rel))
	if names, ok := packageNamesCache[dir]; ok {
		return names
	}
	names := map[string]bool{}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || strings.HasSuffix(e.Name(), "_test.go") {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(dir, e.Name()), nil, parser.SkipObjectResolution)
		if err != nil {
			continue
		}
		ast.Inspect(f, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.FuncDecl:
				names[x.Name.Name] = true
			case *ast.StructType:
				for _, fl := range x.Fields.List {
					if _, ok := fl.Type.(*ast.FuncType); ok {
						for _, id := range fl.Names {
							names[id.Name] = true
						}
					}
				}
			}

			return true
		})
	}
	packageNamesCache[dir] = names

	return names
}

// exportedDTOName — DTO запроса и ответа, payload и модель хранилища по имени типа.
var exportedDTOName = regexp.MustCompile(`^[A-Z]\w*(?:Request|Response|Payload|Model|Row|Record)$`)

const exportedDTOMsg = "exported type %s is not used by another package of the project — unexported (modules/go/checklist.md item 25) (exported-internal-type)"

var externalUsesCache = map[string]map[string]bool{}

// externalUses — «путь пакета.Имя» каждого обращения кода одного пакета проекта к имени другого его пакета (с тестами,
// без vendor/ и testdata/); внешний тест пакета (каталог тот же) — не другой пакет.
func externalUses(fset *token.FileSet, root string) map[string]bool {
	if uses, ok := externalUsesCache[root]; ok {
		return uses
	}
	uses := map[string]bool{}
	module := modulePath(root)
	files, _ := goFiles(root)
	for _, rel := range files {
		f, err := parser.ParseFile(fset, filepath.Join(root, rel), nil, parser.SkipObjectResolution)
		if err != nil || module == "" {
			continue
		}
		self := module + "/" + filepath.ToSlash(filepath.Dir(rel))
		own := map[string]string{}
		for name, path := range imports(f) {
			if strings.HasPrefix(path, module+"/") && path != self {
				own[name] = path
			}
		}
		ast.Inspect(f, func(n ast.Node) bool {
			if sel, ok := n.(*ast.SelectorExpr); ok {
				if id, ok := sel.X.(*ast.Ident); ok && own[id.Name] != "" {
					uses[own[id.Name]+"."+sel.Sel.Name] = true
				}
			}

			return true
		})
	}
	externalUsesCache[root] = uses

	return uses
}

// exportedDTOs — экспортируемый DTO, payload или модель пакета точки входа или инфраструктуры, к которому не обращается
// ни один другой пакет проекта: нужен только внутри пакета (кандидат — тип может быть в контракте генератора).
func exportedDTOs(fset *token.FileSet, file *ast.File, pos func(token.Pos) token.Position, root, rel string) []finding {
	module := modulePath(root)
	if module == "" || ast.IsGenerated(file) {
		return nil
	}
	pkg := module + "/" + filepath.ToSlash(filepath.Dir(rel))
	uses := externalUses(fset, root)
	var out []finding
	for _, d := range file.Decls {
		g, ok := d.(*ast.GenDecl)
		if !ok || g.Tok != token.TYPE {
			continue
		}
		for _, s := range g.Specs {
			if ts, ok := s.(*ast.TypeSpec); ok && exportedDTOName.MatchString(ts.Name.Name) && !uses[pkg+"."+ts.Name.Name] {
				out = append(out, finding{pos(ts.Name.Pos()), fmt.Sprintf(exportedDTOMsg, ts.Name.Name)})
			}
		}
	}

	return out
}

var moduleCache = map[string]string{}

// currentRoot — корень проверяемого проекта (checkFile): правила профиля читают из его go.mod версии SDK (requiredVersion).
var currentRoot string

var requireCache = map[string]string{}

// requiredVersion — версия зависимости из go.mod корня, чей путь оканчивается на suffix ("/gosdk-db-core"); "" — go.mod
// нет или зависимости в нём нет.
func requiredVersion(root, suffix string) string {
	key := root + "\x00" + suffix
	if v, ok := requireCache[key]; ok {
		return v
	}
	data, _ := os.ReadFile(filepath.Join(root, "go.mod"))
	v := ""
	if m := regexp.MustCompile(`(?m)^\s*(?:require\s+)?\S*` + regexp.QuoteMeta(suffix) + `\s+(v\S+)`).FindSubmatch(data); m != nil {
		v = string(m[1])
	}
	requireCache[key] = v

	return v
}

// versionLess — v меньше w (vMAJOR.MINOR.PATCH; суффикс псевдоверсии и пререлиза не учитывается).
func versionLess(v, w string) bool {
	parse := func(s string) [3]int {
		var n [3]int
		for i, part := range strings.SplitN(strings.TrimPrefix(s, "v"), ".", 3) {
			digits := part
			if j := strings.IndexFunc(part, func(r rune) bool { return r < '0' || r > '9' }); j >= 0 {
				digits = part[:j]
			}
			n[i], _ = strconv.Atoi(digits)
		}

		return n
	}
	a, b := parse(v), parse(w)
	for i := range a {
		if a[i] != b[i] {
			return a[i] < b[i]
		}
	}

	return false
}

// modulePath — путь модуля из go.mod корня проекта ("" — go.mod нет).
func modulePath(root string) string {
	if m, ok := moduleCache[root]; ok {
		return m
	}
	data, _ := os.ReadFile(filepath.Join(root, "go.mod"))
	m := ""
	if found := regexp.MustCompile(`(?m)^module\s+(\S+)`).FindSubmatch(data); found != nil {
		m = string(found[1])
	}
	moduleCache[root] = m

	return m
}

// artifactRef — первая ссылка на артефакт задачи в тексте; id — шаблон ID для этого вида текста (nil — только путь и
// раздел); fixtures — ID фикстур тестового кода пакета, не ссылки.
func artifactRef(text string, id *regexp.Regexp, fixtures map[string]bool) string {
	if m := artifactRefPath.FindString(text); m != "" {
		return m
	}
	if id == nil {
		return ""
	}
	for _, m := range id.FindAllStringSubmatch(text, -1) {
		ref := strings.Join(m[1:], "") // у шаблона строки — две группы, совпала одна
		if !artifactRefAllowed[ref] && !fixtures[ref] {
			return ref
		}
	}

	return ""
}

var fixtureIDsCache = map[string]map[string]bool{}

var quotedString = regexp.MustCompile(`"([^"\\]{1,32})"`)

// fixtureIDs — ID пунктов, которые тестовый код пакета файла (тесты и обвязка того же каталога) держит как фикстуры:
// часть объявленного имени (sprintS1), строка, равная ID ("S1", "DEF-5"), кроме имени подтеста t.Run, и такая же
// строка в файлах фикстур, встроенных через //go:embed (fixtures/*.json заглушки).
var (
	// testFuncName — функции теста, бенчмарка, фаззинга и примера: имя по пункту задачи — ссылка, не фикстура.
	testFuncName = regexp.MustCompile(`^(Test|Benchmark|Fuzz|Example)`)
	// caseNameKeys — поля имени случая табличного теста (без учёта регистра).
	caseNameKeys = map[string]bool{"name": true, "desc": true, "description": true, "title": true, "scenario": true, "case": true, "testname": true}
)

// caseNames — строки-имена случаев табличного теста: у среза анонимных структур — значение поля имени (caseNameKeys), у
// карты с анонимной структурой — строковый ключ. Поле Name именованного типа (фикстура спринта) — не имя случая.
func caseNames(x *ast.CompositeLit) []*ast.BasicLit {
	var elem ast.Expr
	isMap := false
	switch t := x.Type.(type) {
	case *ast.ArrayType:
		elem = t.Elt
	case *ast.MapType:
		elem, isMap = t.Value, true
	}
	if _, ok := elem.(*ast.StructType); !ok {
		return nil
	}
	var out []*ast.BasicLit
	for _, e := range x.Elts {
		if kv, ok := e.(*ast.KeyValueExpr); ok && isMap {
			if lit, ok := kv.Key.(*ast.BasicLit); ok {
				out = append(out, lit)
			}
			e = kv.Value
		}
		row, ok := e.(*ast.CompositeLit)
		if !ok {
			continue
		}
		for _, f := range row.Elts {
			kv, ok := f.(*ast.KeyValueExpr)
			if !ok {
				continue
			}
			key, isKey := kv.Key.(*ast.Ident)
			if lit, ok := kv.Value.(*ast.BasicLit); ok && isKey && caseNameKeys[strings.ToLower(key.Name)] {
				out = append(out, lit)
			}
		}
	}

	return out
}

func fixtureIDs(fset *token.FileSet, root, rel string) map[string]bool {
	dir := filepath.Join(root, filepath.Dir(rel))
	if out, ok := fixtureIDsCache[dir]; ok {
		return out
	}
	out := map[string]bool{}
	name := func(id *ast.Ident) {
		for _, m := range artifactIDInName.FindAllStringSubmatch(id.Name, -1) {
			out[m[1]] = true
		}
	}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || !isTestCode(filepath.ToSlash(filepath.Join(filepath.Dir(rel), e.Name()))) {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(dir, e.Name()), nil, parser.SkipObjectResolution|parser.ParseComments)
		if err != nil {
			continue
		}
		for _, group := range f.Comments {
			for _, c := range group.List {
				if patterns, ok := strings.CutPrefix(c.Text, "//go:embed "); ok {
					embeddedFixtureIDs(dir, strings.Fields(patterns), out)
				}
			}
		}
		subtests := map[*ast.BasicLit]bool{}
		ast.Inspect(f, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.CallExpr:
				if sel, ok := x.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "Run" && len(x.Args) > 0 {
					if lit, ok := x.Args[0].(*ast.BasicLit); ok {
						subtests[lit] = true
					}
				}
			case *ast.CompositeLit: // таблица случаев ([]struct{name string}{{name: "T3"}}, map[string]struct{…}{"T3": …}) — имена подтестов
				for _, lit := range caseNames(x) {
					subtests[lit] = true
				}
			case *ast.BasicLit:
				if x.Kind == token.STRING && !subtests[x] {
					if text, err := strconv.Unquote(x.Value); err == nil && artifactIDExact.MatchString(text) {
						out[text] = true
					}
				}
			case *ast.FuncDecl:
				if !testFuncName.MatchString(x.Name.Name) { // TestAC2_Expired — тест по пункту, а не фикстура
					name(x.Name)
				}
			case *ast.TypeSpec:
				name(x.Name)
			case *ast.ValueSpec:
				for _, id := range x.Names {
					name(id)
				}
			case *ast.Field:
				for _, id := range x.Names {
					name(id)
				}
			case *ast.AssignStmt:
				if x.Tok == token.DEFINE {
					for _, l := range x.Lhs {
						if id, ok := l.(*ast.Ident); ok {
							name(id)
						}
					}
				}
			}

			return true
		})
	}
	fixtureIDsCache[dir] = out

	return out
}

// embeddedFixtureIDs — строки, равные ID, в файлах фикстур по шаблонам //go:embed каталога dir (файл до 1 МБ).
func embeddedFixtureIDs(dir string, patterns []string, out map[string]bool) {
	for _, pattern := range patterns {
		matches, _ := filepath.Glob(filepath.Join(dir, strings.TrimPrefix(strings.Trim(pattern, `"`), "all:")))
		for _, m := range matches {
			_ = filepath.WalkDir(m, func(path string, d os.DirEntry, err error) error {
				if err != nil || d.IsDir() {
					return nil
				}
				if info, err := d.Info(); err != nil || info.Size() > 1<<20 {
					return nil
				}
				data, err := os.ReadFile(path)
				if err != nil {
					return nil
				}
				for _, q := range quotedString.FindAllStringSubmatch(string(data), -1) {
					if artifactIDExact.MatchString(q[1]) {
						out[q[1]] = true
					}
				}

				return nil
			})
		}
	}
}

func artifactRefMsg(ref string) string {
	return fmt.Sprintf("task artifact reference %q: a task artifact is not a lasting reference (core/style.md, «Comments») — write what and why, without an item ID (task-artifact-ref-in-code)", ref)
}

const crossContextMsg = "entry point of context %s imports context %s — contexts share code only through workflows, domains or internal/common (layer-dependency-forbidden)"

// crossContextImports — импорт `internal/entrypoints/{B}/…` из файла `internal/entrypoints/{A}/…` (backend
// architecture/layers.md, «Context A → Context B»); depguard так не выразить без списка контекстов.
func crossContextImports(file *ast.File, pos func(token.Pos) token.Position, module, rel string) []finding {
	parts := strings.SplitN(rel, "/", 4)
	if module == "" || len(parts) < 4 || parts[0] != "internal" || parts[1] != "entrypoints" {
		return nil
	}
	prefix := module + "/internal/entrypoints/"
	var out []finding
	for _, imp := range file.Imports {
		path, _ := strconv.Unquote(imp.Path.Value)
		if !strings.HasPrefix(path, prefix) {
			continue
		}
		if other := strings.SplitN(strings.TrimPrefix(path, prefix), "/", 2)[0]; other != parts[2] {
			out = append(out, finding{pos(imp.Pos()), fmt.Sprintf(crossContextMsg, parts[2], other)})
		}
	}

	return out
}

// isTestCode: тесты и тестовая обвязка (tests/, internal/testsupport/) — в них фиктивные токены и сверка текста ошибки.
func isTestCode(rel string) bool {
	return strings.HasSuffix(rel, "_test.go") || strings.Contains("/"+rel, "/tests/") || strings.Contains("/"+rel, "/internal/testsupport/")
}

const errorTextMsg = "error compared by its text — a sentinel and errors.Is/errors.As: the text changes and a wrap breaks it (sentinel-compare-by-value)"

var textCompare = map[string]bool{"Contains": true, "HasPrefix": true, "HasSuffix": true, "EqualFold": true}

// isErrorText: вызов x.Error() без аргументов — текст ошибки.
func isErrorText(e ast.Expr) bool {
	c, ok := e.(*ast.CallExpr)
	if !ok || len(c.Args) != 0 {
		return false
	}
	sel, ok := c.Fun.(*ast.SelectorExpr)

	return ok && sel.Sel.Name == "Error"
}

const secretMsg = "%s holds a secret literal — read it from config (environment), not code (hardcoded-secret)"

var configKey = regexp.MustCompile(`^[A-Z][A-Z0-9_.-]*$`) // имя переменной окружения или заголовка

var secretName = regexp.MustCompile(`(?i)(token|secret|passw(or)?d|pwd|api_?key|private_?key|credential)`)

// secretLiterals: константа или переменная с именем секрета (token, secret, password, api key…) и значением — строковым
// литералом или склейкой литералов из 16+ символов без пробелов, с буквами и цифрами (имя заголовка, ключ конфига ЗАГЛАВНЫМИ — не находка).
func secretLiterals(spec *ast.ValueSpec, pos func(token.Pos) token.Position) []finding {
	var out []finding
	for i, name := range spec.Names {
		if i >= len(spec.Values) || !secretName.MatchString(name.Name) {
			continue
		}
		text, ok := literalText(spec.Values[i])
		if ok && len(text) >= 16 && !strings.ContainsAny(text, " \t") && !configKey.MatchString(text) && strings.ContainsAny(text, "0123456789") &&
			strings.IndexFunc(text, func(r rune) bool { return r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' }) >= 0 {
			out = append(out, finding{pos(name.Pos()), fmt.Sprintf(secretMsg, name.Name)})
		}
	}

	return out
}

// literalText: значение строкового литерала или склейки литералов через +.
func literalText(e ast.Expr) (string, bool) {
	switch x := e.(type) {
	case *ast.BasicLit:
		if x.Kind != token.STRING {
			return "", false
		}
		s, err := strconv.Unquote(x.Value)

		return s, err == nil
	case *ast.BinaryExpr:
		if x.Op != token.ADD {
			return "", false
		}
		a, ok := literalText(x.X)
		if !ok {
			return "", false
		}
		b, ok := literalText(x.Y)

		return a + b, ok
	case *ast.ParenExpr:
		return literalText(x.X)
	}

	return "", false
}

// mapperNilChecks — mapper-missing-nil-check (conventions.md модуля, п. 9): функция mapper.go с параметром-указателем на
// структуру читает его поле без предшествующей проверки `p == nil` / `p != nil`.
func mapperNilChecks(file *ast.File, pos func(token.Pos) token.Position) []finding {
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil || fn.Type.Params == nil {
			continue
		}
		for _, p := range fn.Type.Params.List {
			star, ok := p.Type.(*ast.StarExpr)
			if !ok {
				continue
			}
			if id, ok := star.X.(*ast.Ident); ok && builtinTypes[id.Name] {
				continue
			}
			for _, name := range p.Names {
				guard, use := token.NoPos, token.NoPos
				ast.Inspect(fn.Body, func(n ast.Node) bool {
					switch x := n.(type) {
					case *ast.BinaryExpr:
						if (x.Op == token.EQL || x.Op == token.NEQ) && (isIdentNil(x.X, x.Y, name.Name) || isIdentNil(x.Y, x.X, name.Name)) && guard == token.NoPos {
							guard = x.Pos()
						}
					case *ast.SelectorExpr:
						if id, ok := x.X.(*ast.Ident); ok && id.Name == name.Name && use == token.NoPos {
							use = x.Pos()
						}
					}

					return true
				})
				if use != token.NoPos && (guard == token.NoPos || guard > use) {
					out = append(out, finding{pos(use), fmt.Sprintf("mapper %s reads %s fields without a nil check — on nil return nil (zero value) first (mapper-missing-nil-check)", fn.Name.Name, name.Name)})
				}
			}
		}
	}

	return out
}

func isIdentNil(a, b ast.Expr, name string) bool {
	id, ok := a.(*ast.Ident)
	n, ok2 := b.(*ast.Ident)

	return ok && ok2 && id.Name == name && n.Name == "nil"
}

// goroutines — unbounded-goroutines (conventions.md модуля, п. 10): go в цикле без ограничения параллелизма (в функции нет
// SetLimit, Acquire семафора или отправки в канал) и goroutine-литерал или функция пакета (`go run()`, тело — в файлах dir)
// без recover() — паника роняет процесс.
func goroutines(file *ast.File, pos func(token.Pos) token.Position, dir string) []finding {
	var out []finding
	var funcs map[string]*ast.FuncDecl
	named := func(name string) *ast.FuncDecl { // функция пакета по имени: этот файл, затем остальные не-тестовые файлы dir
		if funcs == nil {
			funcs = packageFuncs(file, dir)
		}

		return funcs[name]
	}
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		limited := false
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.SelectorExpr:
				if x.Sel.Name == "SetLimit" || x.Sel.Name == "Acquire" {
					limited = true
				}
			case *ast.SendStmt:
				limited = true
			}

			return true
		})
		var visit func(n ast.Node, loop bool)
		visit = func(n ast.Node, loop bool) {
			ast.Inspect(n, func(m ast.Node) bool {
				switch x := m.(type) {
				case *ast.ForStmt:
					if m != n {
						visit(x.Body, true)

						return false
					}
				case *ast.RangeStmt:
					if m != n {
						visit(x.Body, true)

						return false
					}
				case *ast.GoStmt:
					if loop && !limited {
						out = append(out, finding{pos(x.Pos()), "go in a loop without bounded parallelism (errgroup SetLimit, semaphore) (unbounded-goroutines)"})
					} else if lit, ok := x.Call.Fun.(*ast.FuncLit); ok && !hasRecover(lit.Body) {
						out = append(out, finding{pos(x.Pos()), "goroutine without recover() — a panic kills the process; its error and panic go to the tracker or the caller (unbounded-goroutines)"})
					} else if id, ok := x.Call.Fun.(*ast.Ident); ok {
						if fd := named(id.Name); fd != nil && fd.Body != nil && !hasRecover(fd.Body) {
							out = append(out, finding{pos(x.Pos()), fmt.Sprintf("goroutine %s() without recover() in its body — a panic kills the process; its error and panic go to the tracker or the caller (unbounded-goroutines)", id.Name)})
						}
					}
				}

				return true
			})
		}
		visit(fn.Body, false)
	}

	return out
}

// hiddenAsync — hidden-async-in-service (backend patterns/async.md): go в коде домена — асинхронность решает вызывающий
// (workflow, точка входа, раннер); сервис с асинхронным контрактом — остаток ревьюеру.
func hiddenAsync(file *ast.File, pos func(token.Pos) token.Position) []finding {
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		waits := false // wg.Wait()/g.Wait() in the function: bounded fan-out waited before return — synchronous
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			if c, ok := n.(*ast.CallExpr); ok && len(c.Args) == 0 {
				if sel, ok := c.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "Wait" {
					waits = true
				}
			}

			return true
		})
		if waits {
			continue
		}
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			if g, ok := n.(*ast.GoStmt); ok {
				out = append(out, finding{pos(g.Pos()), "go in a domain service — the caller (workflow, entrypoint, runner) decides on async; the service stays synchronous (hidden-async-in-service)"})
			}

			return true
		})
	}

	return out
}

// packageFuncs — функции без получателя: этого файла и остальных не-тестовых .go файлов dir (тот же пакет).
func packageFuncs(file *ast.File, dir string) map[string]*ast.FuncDecl {
	out := map[string]*ast.FuncDecl{}
	add := func(f *ast.File) {
		for _, decl := range f.Decls {
			if fd, ok := decl.(*ast.FuncDecl); ok && fd.Recv == nil {
				if _, seen := out[fd.Name.Name]; !seen {
					out[fd.Name.Name] = fd
				}
			}
		}
	}
	add(file)
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		name := e.Name()
		if e.IsDir() || !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") {
			continue
		}
		f, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, name), nil, parser.SkipObjectResolution)
		if err == nil && f.Name.Name == file.Name.Name {
			add(f)
		}
	}

	return out
}

func hasRecover(body *ast.BlockStmt) bool {
	found := false
	ast.Inspect(body, func(n ast.Node) bool {
		if call, ok := n.(*ast.CallExpr); ok {
			if id, ok := call.Fun.(*ast.Ident); ok && id.Name == "recover" {
				found = true
			}
		}
		if d, ok := n.(*ast.DeferStmt); ok { // a deferred recovery helper: safego.Recover(ctx), recoverPanic()
			name := ""
			switch fn := d.Call.Fun.(type) {
			case *ast.Ident:
				name = fn.Name
			case *ast.SelectorExpr:
				name = fn.Sel.Name
			}
			if strings.Contains(strings.ToLower(name), "recover") {
				found = true
			}
		}

		return !found
	})

	return found
}

var swagRouter = regexp.MustCompile(`@Router\s+\S*\{(id|\w+_id|\w+Id)\}`)
var swag404 = regexp.MustCompile(`@Failure\s+404\b`)
var swagDelete = regexp.MustCompile(`(?i)@Router\s+\S+\s+\[delete\]`)
var swagSuccess = regexp.MustCompile(`@Success\s+(\d+)`)
var idempotentMark = regexp.MustCompile(`(?i)\bidempotent\b|идемпотентн|\balways 204\b|всегда 204`)
var notIdempotent = regexp.MustCompile(`(?i)\b(?:not|non)[\s-]+idempotent\b`)
var swagRouterAny = regexp.MustCompile(`@Router\s`)

// idempotentDelete — DELETE связи, по замыслу всегда 204 (нет записи — тот же 204): в комментарии слово «idempotent»,
// единственный @Success — 204; @Failure 404 ему не нужен.
func idempotentDelete(text string) bool {
	codes := swagSuccess.FindAllStringSubmatch(text, -1)

	return swagDelete.MatchString(text) && len(swagRouterAny.FindAllString(text, -1)) == 1 &&
		idempotentMark.MatchString(text) && !notIdempotent.MatchString(text) && len(codes) == 1 && codes[0][1] == "204"
}

var swagAnyRouter = regexp.MustCompile(`@Router\s`)
var swagSecurity = regexp.MustCompile(`@Security\s`)
var swag401 = regexp.MustCompile(`@Failure\s+401\b`)
var swag403 = regexp.MustCompile(`@Failure\s+403\b`)
var permissionMiddleware = regexp.MustCompile(`(?i)RequirePermission|PermissionMiddleware`)

// swagger404 — swagger-status-mismatch (backend architecture/rest-api.md, «Statuses»): swag-комментарий функции с id в пути
// @Router без @Failure 404 — запись не найдена или чужая отдаёт 404 (кроме идемпотентного DELETE: «idempotent» в комментарии,
// только @Success 204); @Security без @Failure 401; routes.go пакета
// вешает middleware прав (RequirePermission…) — @Router без @Failure 403: обработчик, зарегистрированный в routes.go, —
// только если middleware прав на его маршруте или в группе (Use); CSRF и сессия — не права; не найденный там — по пакету.
func swagger404(file *ast.File, pos func(token.Pos) token.Position, dir string) []finding {
	var out []finding
	routes, _ := os.ReadFile(filepath.Join(dir, "routes.go"))
	perm := permissionMiddleware.Match(routes)
	routePerm := routePermissions(routes)
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Doc == nil {
			continue
		}
		text := fn.Doc.Text()
		if swagRouter.MatchString(text) && !swag404.MatchString(text) && !idempotentDelete(text) {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf("%s: @Router with an id in the path has no @Failure 404 (swagger-status-mismatch)", fn.Name.Name)})
		}
		if swagSecurity.MatchString(text) && !swag401.MatchString(text) {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf("%s: @Security without @Failure 401 (swagger-status-mismatch)", fn.Name.Name)})
		}
		needs, known := routePerm[fn.Name.Name]
		if !known {
			needs = perm
		}
		if needs && swagAnyRouter.MatchString(text) && !swag403.MatchString(text) {
			out = append(out, finding{pos(fn.Pos()), fmt.Sprintf("%s: routes.go applies a permission middleware — no @Failure 403 (swagger-status-mismatch)", fn.Name.Name)})
		}
	}

	return out
}

var routeMethods = map[string]bool{"GET": true, "POST": true, "PUT": true, "PATCH": true, "DELETE": true, "HEAD": true,
	"OPTIONS": true, "Any": true, "Handle": true}

// routePermissions — обработчики routes.go → стоит ли на их маршруте middleware прав: аргумент регистрации маршрута
// или Use группы (группа наследует флаг родителя, Use действует на маршруты после него). Обработчик — последний
// аргумент `h.Name()` / `h.Name` / `Name`; несколько регистраций — права хоть на одной. Middleware в локальной переменной —
// по её значению; аргумент-идентификатор без локального значения — пусто (суждение по пакету).
func routePermissions(src []byte) map[string]bool {
	out := map[string]bool{}
	if len(src) == 0 {
		return out
	}
	fset := token.NewFileSet()
	f, err := parser.ParseFile(fset, "routes.go", src, 0)
	if err != nil {
		return out
	}
	text := func(n ast.Node) string {
		return string(src[fset.Position(n.Pos()).Offset:fset.Position(n.End()).Offset])
	}
	group := map[string]bool{} // переменная группы → middleware прав в ней
	vars := map[string]bool{}  // локальная переменная → это middleware прав (`view := RequirePermissionMiddleware(…)`)
	for _, d := range f.Decls {
		ast.Inspect(d, func(n ast.Node) bool {
			if a, ok := n.(*ast.AssignStmt); ok && len(a.Lhs) == len(a.Rhs) {
				for i, l := range a.Lhs {
					if id, ok := l.(*ast.Ident); ok {
						vars[id.Name] = vars[id.Name] || permissionMiddleware.MatchString(text(a.Rhs[i]))
					}
				}
			}
			if v, ok := n.(*ast.ValueSpec); ok && len(v.Names) == len(v.Values) {
				for i, id := range v.Names {
					vars[id.Name] = vars[id.Name] || permissionMiddleware.MatchString(text(v.Values[i]))
				}
			}
			return true
		})
	}
	unknown := false // аргумент-идентификатор не разрешён — суждение по пакету (вызывающий)
	recvOf := func(e ast.Expr) string {
		if id, ok := e.(*ast.Ident); ok {
			return id.Name
		}
		return ""
	}
	hasPerm := func(args []ast.Expr) bool {
		perm := false
		for _, a := range args {
			if permissionMiddleware.MatchString(text(a)) {
				perm = true
			} else if id, ok := a.(*ast.Ident); ok {
				p, known := vars[id.Name]
				perm = perm || p
				unknown = unknown || !known
			}
		}
		return perm
	}
	ast.Inspect(f, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.AssignStmt: // g := parent.Group(…, middleware…)
			if len(x.Lhs) == 1 && len(x.Rhs) == 1 {
				if c, ok := x.Rhs[0].(*ast.CallExpr); ok {
					if sel, ok := c.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "Group" {
						if id, ok := x.Lhs[0].(*ast.Ident); ok {
							group[id.Name] = group[recvOf(sel.X)] || hasPerm(c.Args)
						}
					}
				}
			}
		case *ast.CallExpr:
			sel, ok := x.Fun.(*ast.SelectorExpr)
			if !ok || len(x.Args) == 0 {
				return true
			}
			g := recvOf(sel.X)
			if sel.Sel.Name == "Use" {
				if hasPerm(x.Args) {
					group[g] = true
				}
				return true
			}
			if !routeMethods[sel.Sel.Name] {
				return true
			}
			last := x.Args[len(x.Args)-1]
			if c, ok := last.(*ast.CallExpr); ok {
				last = c.Fun
			}
			name := ""
			switch h := last.(type) {
			case *ast.SelectorExpr:
				name = h.Sel.Name
			case *ast.Ident:
				name = h.Name
			}
			if name != "" {
				out[name] = out[name] || group[g] || hasPerm(x.Args[:len(x.Args)-1])
			}
		}
		return true
	})
	if unknown {
		return map[string]bool{}
	}

	return out
}

const nPlusOneMsg = "%s in a loop — a storage query per item (N+1): one query by the set of ids (WHERE id IN …) or a batch method; a one-pass loop or a known small set — not a finding (n-plus-one-query)"
const externalLoopMsg = "%s in a loop — an external call per item: the API's batch method or calls in parallel with a limit (errgroup SetLimit) (external-call-in-loop)"

// Имя типа хранилища и внешнего клиента (интерфейс порта или структура адаптера): OrderRepository, CacheRepository, Repo, *httpclient.Client.
var repoType = regexp.MustCompile(`(Repository|Repo)$`)
var clientType = regexp.MustCompile(`Client$`)

// Пакетный метод — явные формы: Batch, Many, ByIDs/ByOrderIDs, InIDs/InOrderIDs, WhereIn (не SignIn, CheckIn, LogIn, Insert).
var batchMethod = regexp.MustCompile(`Batch|Many|(By|In)([A-Z]\w*)?I[Dd]s|WhereIn`)

// Клиенты SQL и pgx (путь пакета → типы) и их методы запроса.
var sqlTypes = map[string]map[string]bool{
	"database/sql":                    {"DB": true, "Tx": true, "Conn": true}, // Stmt — подготовлен для цикла
	"github.com/jackc/pgx/v4":         {"Conn": true, "Tx": true},
	"github.com/jackc/pgx/v5":         {"Conn": true, "Tx": true},
	"github.com/jackc/pgx/v4/pgxpool": {"Pool": true, "Conn": true, "Tx": true},
	"github.com/jackc/pgx/v5/pgxpool": {"Pool": true, "Conn": true, "Tx": true},
}
var sqlMethod = regexp.MustCompile(`^(Query|QueryRow|Exec)(Context)?$`)

const clientTimeoutMsg = "%s — no timeout: the default client waits forever; a client with Timeout from config (external-call-without-timeout)"

// clientNoTimeout — кандидат external-call-without-timeout (software/patterns/external-calls.md#timeouts): литерал
// http.Client{} без поля Timeout, вызов http.Get/Post/Head/PostForm и http.DefaultClient (клиент без таймаута).
// Таймаут, заданный после литерала (c.Timeout = …) или через ctx запроса, проверяет ревьюер.
func clientNoTimeout(file *ast.File, pos func(token.Pos) token.Position, imps map[string]string) []finding {
	isHTTP := func(e ast.Expr) bool {
		id, ok := e.(*ast.Ident)

		return ok && imps[id.Name] == "net/http"
	}
	var out []finding
	ast.Inspect(file, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.CompositeLit:
			sel, ok := x.Type.(*ast.SelectorExpr)
			if !ok || sel.Sel.Name != "Client" || !isHTTP(sel.X) {
				return true
			}
			for _, el := range x.Elts {
				if kv, ok := el.(*ast.KeyValueExpr); ok {
					if k, ok := kv.Key.(*ast.Ident); ok && k.Name == "Timeout" {
						return true
					}
				}
			}
			out = append(out, finding{pos(x.Pos()), fmt.Sprintf(clientTimeoutMsg, "http.Client{} without Timeout")})
		case *ast.CallExpr:
			if sel, ok := ast.Unparen(x.Fun).(*ast.SelectorExpr); ok && isHTTP(sel.X) && sel.Sel.Name != "Do" && httpCalls[sel.Sel.Name] {
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf(clientTimeoutMsg, "http."+sel.Sel.Name)})
			}
		case *ast.SelectorExpr:
			if x.Sel.Name == "DefaultClient" && isHTTP(x.X) {
				out = append(out, finding{pos(x.Pos()), fmt.Sprintf(clientTimeoutMsg, "http.DefaultClient")})
			}
		}

		return true
	})

	return out
}

// Запросы net/http: функции пакета и методы *http.Client.
var httpCalls = map[string]bool{"Do": true, "Get": true, "Post": true, "Head": true, "PostForm": true}

// loopCalls — кандидаты n-plus-one-query и external-call-in-loop: в теле range и цикла по индексу (и вложенных блоках) — вызов метода
// у значения, тип которого (параметр функции, var, поле структуры получателя метода — по объявлению, без go/types) назван
// *Repository/*Repo (n-plus-one-query) или *Client (external-call-in-loop); Query/QueryRow/Exec[Context] у *sql.DB/Tx/Conn
// и pgx; http.Get/Post/Head/PostForm, http.DefaultClient. Не кандидат: пакетный метод (batchMethod), range по литералу
// ([]T{a, b}, 3) и по каналу (воркер), for {} и for cond {} (страницы, опрос), цикл повторов и страниц (attempt, retry, page,
// cursor, offset), цикл, тело которого кончается
// безусловным break/return (один проход), тело goroutine и замыкания в цикле
// (go в цикле — unbounded-goroutines, замыкание errgroup — ограниченный параллелизм).
func loopCalls(file *ast.File, pos func(token.Pos) token.Position, imps map[string]string, fields map[string]map[string]ast.Expr) []finding {
	var out []finding
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		vars := map[string]ast.Expr{} // имя → тип: параметры функции и её замыканий, var с типом
		addFields := func(fl *ast.FieldList) {
			if fl == nil {
				return
			}
			for _, f := range fl.List {
				for _, id := range f.Names {
					vars[id.Name] = f.Type
				}
			}
		}
		addFields(fn.Type.Params)
		recv, recvFields := "", map[string]ast.Expr(nil)
		if fn.Recv != nil && len(fn.Recv.List) == 1 && len(fn.Recv.List[0].Names) == 1 {
			recv, recvFields = fn.Recv.List[0].Names[0].Name, fields[recvTypeName(fn.Recv.List[0].Type)]
		}
		ast.Inspect(fn.Body, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.FuncLit:
				addFields(x.Type.Params)
			case *ast.ValueSpec:
				if x.Type != nil {
					for _, id := range x.Names {
						vars[id.Name] = x.Type
					}
				}
			}

			return true
		})
		typeOf := func(e ast.Expr) ast.Expr {
			switch x := ast.Unparen(e).(type) {
			case *ast.Ident:
				return vars[x.Name]
			case *ast.SelectorExpr:
				if id, ok := x.X.(*ast.Ident); ok && id.Name == recv && recvFields != nil {
					return recvFields[x.Sel.Name]
				}
			}

			return nil
		}
		check := func(call *ast.CallExpr) {
			sel, ok := ast.Unparen(call.Fun).(*ast.SelectorExpr)
			if !ok || batchMethod.MatchString(sel.Sel.Name) {
				return
			}
			if id, ok := sel.X.(*ast.Ident); ok && imps[id.Name] == "net/http" && vars[id.Name] == nil {
				if httpCalls[sel.Sel.Name] {
					out = append(out, finding{pos(call.Pos()), fmt.Sprintf(externalLoopMsg, "http."+sel.Sel.Name)})
				}

				return
			}
			if inner, ok := sel.X.(*ast.SelectorExpr); ok && inner.Sel.Name == "DefaultClient" {
				if id, ok := inner.X.(*ast.Ident); ok && imps[id.Name] == "net/http" && httpCalls[sel.Sel.Name] {
					out = append(out, finding{pos(call.Pos()), fmt.Sprintf(externalLoopMsg, "http.DefaultClient."+sel.Sel.Name)})
				}

				return
			}
			pkg, name := typeName(typeOf(sel.X), imps)
			what := exprText(sel.X) + "." + sel.Sel.Name
			switch {
			case name == "":
			case pkg == "net/http" && name == "Client":
				if httpCalls[sel.Sel.Name] {
					out = append(out, finding{pos(call.Pos()), fmt.Sprintf(externalLoopMsg, what)})
				}
			case sqlTypes[pkg][name]:
				if sqlMethod.MatchString(sel.Sel.Name) {
					out = append(out, finding{pos(call.Pos()), fmt.Sprintf(nPlusOneMsg, what)})
				}
			case repoType.MatchString(name):
				out = append(out, finding{pos(call.Pos()), fmt.Sprintf(nPlusOneMsg, what)})
			case clientType.MatchString(name):
				out = append(out, finding{pos(call.Pos()), fmt.Sprintf(externalLoopMsg, what)})
			}
		}
		var visit func(n ast.Node, loop bool)
		visit = func(n ast.Node, loop bool) {
			ast.Inspect(n, func(m ast.Node) bool {
				switch x := m.(type) {
				case *ast.GoStmt:
					return false // go в цикле — unbounded-goroutines
				case *ast.FuncLit:
					if loop {
						return false // замыкание в цикле — не прямой вызов (errgroup с лимитом, колбэк транзакции)
					}
					visit(x.Body, false)

					return false
				case *ast.RangeStmt:
					if m != n {
						_, lit := ast.Unparen(x.X).(*ast.CompositeLit)
						_, ch := typeOf(x.X).(*ast.ChanType) // воркер читает канал — не проход по набору
						if lit || ch || isBasicLit(x.X) || onePass(x.Body) {
							visit(x.Body, loop)
						} else {
							visit(x.Body, true)
						}

						return false
					}
				case *ast.ForStmt:
					if m != n {
						visit(x.Body, loop || indexLoop(x) && !onePass(x.Body))

						return false
					}
				case *ast.CallExpr:
					if loop {
						check(x)
					}
				}

				return true
			})
		}
		visit(fn.Body, false)
	}

	return out
}

// Переменная цикла повторов и страниц — словом имени (attempt, maxRetries, page_no, nextCursor; не entry, registry).
var retryVar = regexp.MustCompile(`(^|_)(attempt|retr(y|ies)|tr(y|ies)|page|cursor|offset)|(Attempt|Retr(y|ies)|Tr(y|ies)|Page|Cursor|Offset)`)

// indexLoop: цикл по индексу (for i := 0; i < n; i++) — проход по набору; for {} и for cond {} (страницы, опрос, повтор
// до успеха) и цикл повторов — не проход по набору.
func indexLoop(f *ast.ForStmt) bool {
	if f.Cond == nil || f.Init == nil && f.Post == nil {
		return false
	}
	if a, ok := f.Init.(*ast.AssignStmt); ok && len(a.Lhs) > 0 {
		if id, ok := a.Lhs[0].(*ast.Ident); ok && retryVar.MatchString(id.Name) {
			return false
		}
	}

	return true
}

func isBasicLit(e ast.Expr) bool {
	_, ok := ast.Unparen(e).(*ast.BasicLit)

	return ok
}

// onePass: тело цикла кончается безусловным break или return — цикл делает один проход (первое совпадение).
func onePass(body *ast.BlockStmt) bool {
	if len(body.List) == 0 {
		return false
	}
	switch s := body.List[len(body.List)-1].(type) {
	case *ast.ReturnStmt:
		return true
	case *ast.BranchStmt:
		return s.Tok == token.BREAK && s.Label == nil
	}

	return false
}

// typeName — путь пакета ("" — свой) и имя типа: T, *T, pkg.T, T[K] → имя T.
func typeName(e ast.Expr, imps map[string]string) (string, string) {
	if e == nil {
		return "", ""
	}
	if s, ok := e.(*ast.StarExpr); ok {
		e = s.X
	}
	switch x := e.(type) {
	case *ast.IndexExpr:
		e = x.X
	case *ast.IndexListExpr:
		e = x.X
	}
	switch x := e.(type) {
	case *ast.Ident:
		return "", x.Name
	case *ast.SelectorExpr:
		if id, ok := x.X.(*ast.Ident); ok {
			return imps[id.Name], x.Sel.Name
		}
	}

	return "", ""
}

// exprText — получатель вызова для сообщения: a, a.b, иначе «value».
func exprText(e ast.Expr) string {
	switch x := ast.Unparen(e).(type) {
	case *ast.Ident:
		return x.Name
	case *ast.SelectorExpr:
		return exprText(x.X) + "." + x.Sel.Name
	}

	return "value"
}

var structFieldsCache = map[string]map[string]map[string]ast.Expr{}

// structFields — поля структур пакета файла (все .go каталога, без тестов): тип → поле → выражение типа.
func structFields(fset *token.FileSet, root, rel string) map[string]map[string]ast.Expr {
	dir := filepath.Join(root, filepath.Dir(rel))
	if out, ok := structFieldsCache[dir]; ok {
		return out
	}
	out := map[string]map[string]ast.Expr{}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || strings.HasSuffix(e.Name(), "_test.go") {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(dir, e.Name()), nil, parser.SkipObjectResolution)
		if err != nil {
			continue
		}
		for _, decl := range f.Decls {
			g, ok := decl.(*ast.GenDecl)
			if !ok || g.Tok != token.TYPE {
				continue
			}
			for _, spec := range g.Specs {
				ts := spec.(*ast.TypeSpec)
				st, ok := ts.Type.(*ast.StructType)
				if !ok {
					continue
				}
				fs := map[string]ast.Expr{}
				for _, fl := range st.Fields.List {
					for _, id := range fl.Names {
						fs[id.Name] = fl.Type
					}
				}
				out[ts.Name.Name] = fs
			}
		}
	}
	structFieldsCache[dir] = out

	return out
}

const sharedFreeFuncMsg = "free function %s is called by %d functions of the package and sits in a file with methods — a method, if it uses the receiver, or its own file by meaning, not helpers.go (go conventions.md item 17) (free-function-over-type)"

// freeFuncAllowed — конструктор (new…, restore…) и функция-опция (with…): префикс, затем заглавная буква или конец
// имени (withdraw, newest, restored — не исключения).
var freeFuncAllowed = regexp.MustCompile(`^(?:[Nn]ew|[Rr]estore|[Ww]ith)(?:[A-Z]|$)`)

// sharedFreeFuncs — функция без получателя в файле с методами, которую вызывают две и более функции пакета (без
// тестов): не приватный шаг одного метода (go conventions.md п. 17). Конструкторы, функции-опции и экспортируемая
// функция пакета pkg/ (API компонента) — не находка.
func sharedFreeFuncs(file *ast.File, pos func(token.Pos) token.Position, root, rel string) []finding {
	if ast.IsGenerated(file) || file.Name.Name == "main" {
		return nil
	}
	component := strings.HasPrefix(filepath.ToSlash(rel), "pkg/")
	var free []*ast.FuncDecl
	methods := false
	for _, d := range file.Decls {
		fd, ok := d.(*ast.FuncDecl)
		if !ok {
			continue
		}
		if fd.Recv != nil {
			methods = true

			continue
		}
		n := fd.Name.Name
		if n == "init" || freeFuncAllowed.MatchString(n) || (component && ast.IsExported(n)) {
			continue
		}
		free = append(free, fd)
	}
	if !methods || len(free) == 0 {
		return nil
	}
	callers := packageCallers(file.Name.Name, filepath.Join(root, filepath.Dir(rel)))
	var out []finding
	for _, fd := range free {
		if n := len(callers[fd.Name.Name]); n >= 2 {
			out = append(out, finding{pos(fd.Name.Pos()), fmt.Sprintf(sharedFreeFuncMsg, fd.Name.Name, n)})
		}
	}

	return out
}

var packageCallersCache = map[string]map[string]map[string]bool{}

// packageCallers — имя функции пакета → функции и методы пакета, которые вызывают её по имени: не-тестовые .go
// каталога, входящие в текущую сборку (build-теги, суффиксы GOOS/GOARCH), без сгенерированных. Имя, объявленное в
// функции (параметр, результат, получатель, локальная переменная — где угодно в её теле), затеняет функцию пакета:
// вызовы этого имени в ней не считаются; рекурсивный вызов себя — тоже.
func packageCallers(pkg, dir string) map[string]map[string]bool {
	key := dir + "\x00" + pkg
	if out, ok := packageCallersCache[key]; ok {
		return out
	}
	out := map[string]map[string]bool{}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		name := e.Name()
		if e.IsDir() || !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") {
			continue
		}
		if ok, err := build.Default.MatchFile(dir, name); err != nil || !ok {
			continue
		}
		f, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, name), nil, parser.SkipObjectResolution|parser.ParseComments)
		if err != nil || f.Name.Name != pkg || ast.IsGenerated(f) {
			continue
		}
		for _, d := range f.Decls {
			fd, ok := d.(*ast.FuncDecl)
			if !ok || fd.Body == nil {
				continue
			}
			caller := name + ":" + fd.Name.Name
			if fd.Recv != nil && len(fd.Recv.List) > 0 {
				caller = name + ":" + recvTypeName(fd.Recv.List[0].Type) + "." + fd.Name.Name
			}
			local := localNames(fd)
			ast.Inspect(fd.Body, func(n ast.Node) bool {
				call, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				id, ok := call.Fun.(*ast.Ident)
				if !ok || local[id.Name] || (fd.Recv == nil && id.Name == fd.Name.Name) {
					return true
				}
				if out[id.Name] == nil {
					out[id.Name] = map[string]bool{}
				}
				out[id.Name][caller] = true

				return true
			})
		}
	}
	packageCallersCache[key] = out

	return out
}

// localNames — имена, объявленные внутри функции: получатель, параметры, результаты, параметры и результаты
// литералов функций, переменные (:=, var, range), константы и типы тела.
func localNames(fd *ast.FuncDecl) map[string]bool {
	names := map[string]bool{}
	fields := func(fl *ast.FieldList) {
		if fl == nil {
			return
		}
		for _, f := range fl.List {
			for _, id := range f.Names {
				names[id.Name] = true
			}
		}
	}
	fields(fd.Recv)
	fields(fd.Type.Params)
	fields(fd.Type.Results)
	ast.Inspect(fd.Body, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.FuncLit:
			fields(x.Type.Params)
			fields(x.Type.Results)
		case *ast.AssignStmt:
			if x.Tok == token.DEFINE {
				for _, l := range x.Lhs {
					if id, ok := l.(*ast.Ident); ok {
						names[id.Name] = true
					}
				}
			}
		case *ast.RangeStmt:
			if x.Tok == token.DEFINE {
				for _, l := range []ast.Expr{x.Key, x.Value} {
					if id, ok := l.(*ast.Ident); ok {
						names[id.Name] = true
					}
				}
			}
		case *ast.ValueSpec:
			for _, id := range x.Names {
				names[id.Name] = true
			}
		case *ast.TypeSpec:
			names[x.Name.Name] = true
		}

		return true
	})

	return names
}

const singleImplMsg = "interface %s has one implementation (%s) in the same layer — the type itself, unless a test substitutes it or it wraps an external system (core/principles.md, «Simplicity») (speculative-generality)"

var methodSetsCache = map[string]map[string]map[string]bool{}

// methodSets — «каталог.Тип» → имена методов типа (получатель T и *T), все .go модуля без тестов и тестовой обвязки:
// фейк теста — не реализация.
func methodSets(fset *token.FileSet, root string) map[string]map[string]bool {
	if sets, ok := methodSetsCache[root]; ok {
		return sets
	}
	sets := map[string]map[string]bool{}
	files, _ := goFiles(root)
	for _, rel := range files {
		if isTestCode(filepath.ToSlash(rel)) {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(root, rel), nil, parser.SkipObjectResolution)
		if err != nil || ast.IsGenerated(f) {
			continue
		}
		for _, d := range f.Decls {
			fd, ok := d.(*ast.FuncDecl)
			if !ok || fd.Recv == nil || len(fd.Recv.List) == 0 {
				continue
			}
			key := filepath.ToSlash(filepath.Dir(rel)) + "." + recvTypeName(fd.Recv.List[0].Type)
			if sets[key] == nil {
				sets[key] = map[string]bool{}
			}
			sets[key][fd.Name.Name] = true
		}
	}
	methodSetsCache[root] = sets

	return sets
}

// layerOf — слой каталога: internal/<слой> (domains, workflows, infrastructure, entrypoints, app…); пакет pkg/ —
// отдельный компонент; иначе — сам каталог.
func layerOf(dir string) string {
	parts := strings.Split(dir, "/")
	if len(parts) >= 2 && (parts[0] == "internal" || parts[0] == "pkg") {
		if parts[0] == "pkg" {
			return dir
		}

		return parts[0] + "/" + parts[1]
	}

	return dir
}

// singleImplInterfaces — интерфейс модуля с одной реализацией, и она в том же слое (core review-tags.md,
// speculative-generality): абстракция без второго потребителя. Порт домена или репозитория с реализацией в
// infrastructure, интерфейс точки входа над доменом — граница слоя, не находка. Реализация — тип модуля, у которого
// есть все методы интерфейса (по имени, без типов); интерфейс со встроенным интерфейсом и пустой — не проверяются;
// реализация вне модуля (SDK, стандартная библиотека) не видна — поэтому кандидат.
func singleImplInterfaces(fset *token.FileSet, file *ast.File, pos func(token.Pos) token.Position, root, rel string) []finding {
	if ast.IsGenerated(file) {
		return nil
	}
	dir := filepath.ToSlash(filepath.Dir(rel))
	var sets map[string]map[string]bool
	var out []finding
	for _, d := range file.Decls {
		g, ok := d.(*ast.GenDecl)
		if !ok || g.Tok != token.TYPE {
			continue
		}
		for _, s := range g.Specs {
			ts, ok := s.(*ast.TypeSpec)
			if !ok || ts.TypeParams != nil {
				continue
			}
			it, ok := ts.Type.(*ast.InterfaceType)
			if !ok || it.Methods == nil || len(it.Methods.List) == 0 {
				continue
			}
			var names []string
			for _, m := range it.Methods.List {
				if len(m.Names) == 0 {
					names = nil

					break
				}
				for _, id := range m.Names {
					names = append(names, id.Name)
				}
			}
			if len(names) == 0 {
				continue
			}
			if sets == nil {
				sets = methodSets(fset, root)
			}
			var impls []string
			for key, ms := range sets {
				all := true
				for _, n := range names {
					all = all && ms[n]
				}
				if all {
					impls = append(impls, key)
				}
			}
			if len(impls) != 1 {
				continue
			}
			implDir := impls[0][:strings.LastIndex(impls[0], ".")]
			if layerOf(implDir) == layerOf(dir) {
				out = append(out, finding{pos(ts.Name.Pos()), fmt.Sprintf(singleImplMsg, ts.Name.Name, impls[0])})
			}
		}
	}

	return out
}

// sharedDomainDirs — общий код внутри internal/domains (старая раскладка), не отдельный домен.
var sharedDomainDirs = map[string]bool{"common": true, "shared": true}

var workflowDomainsCache = map[string][]string{}

// workflowDomains — домены internal/domains/{x}, которые импортирует код пакета workflow (все его файлы без тестов:
// вспомогательные файлы — тот же пакет; подпакеты workflows импортировать нельзя — depguard workflow-no-workflow);
// модули одного домена — один домен, internal/domains/common и shared — не домен.
func workflowDomains(fset *token.FileSet, root, rel string) []string {
	dir := filepath.Join(root, filepath.Dir(rel))
	if d, ok := workflowDomainsCache[dir]; ok {
		return d
	}
	prefix := modulePath(root) + "/internal/domains/"
	seen := map[string]bool{}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".go") || strings.HasSuffix(e.Name(), "_test.go") {
			continue
		}
		f, err := parser.ParseFile(fset, filepath.Join(dir, e.Name()), nil, parser.ImportsOnly)
		if err != nil {
			continue
		}
		for _, imp := range f.Imports {
			path, _ := strconv.Unquote(imp.Path.Value)
			if !strings.HasPrefix(path, prefix) {
				continue
			}
			if d := strings.SplitN(strings.TrimPrefix(path, prefix), "/", 2)[0]; d != "" && !sharedDomainDirs[d] {
				seen[d] = true
			}
		}
	}
	domains := make([]string, 0, len(seen))
	for d := range seen {
		domains = append(domains, d)
	}
	sort.Strings(domains)
	workflowDomainsCache[dir] = domains

	return domains
}

const workflowSingleDomainMsg = "workflow %s: its package depends on %s — a scenario of one domain belongs in its service or Command; a workflow — when two or more domains take part (workflow-single-domain)"

// workflowSingleDomain — workflow в пакете internal/workflows/** (экспортируемая структура …Workflow или с методом Exec,
// кроме …Manager — менеджера транзакций), пакет которого (со вспомогательными файлами) зависит не больше чем от одного
// домена (backend architecture/layers.md, «Service, Command/Query, Workflow»): кандидат — домен может прийти через порт
// пакета или internal/common, решает ревьюер.
func workflowSingleDomain(fset *token.FileSet, file *ast.File, pos func(token.Pos) token.Position, root, rel string) []finding {
	var out []finding
	dir := filepath.ToSlash(filepath.Dir(rel))
	for _, d := range file.Decls {
		g, ok := d.(*ast.GenDecl)
		if !ok || g.Tok != token.TYPE {
			continue
		}
		for _, s := range g.Specs {
			ts, ok := s.(*ast.TypeSpec)
			if !ok || !ts.Name.IsExported() || strings.HasSuffix(ts.Name.Name, "Manager") {
				continue
			}
			if _, ok := ts.Type.(*ast.StructType); !ok {
				continue
			}
			if !strings.HasSuffix(ts.Name.Name, "Workflow") && !methodSets(fset, root)[dir+"."+ts.Name.Name]["Exec"] {
				continue
			}
			domains := workflowDomains(fset, root, rel)
			if len(domains) > 1 {
				return out
			}
			what := "no domain"
			if len(domains) == 1 {
				what = "one domain (" + domains[0] + ")"
			}
			out = append(out, finding{pos(ts.Name.Pos()), fmt.Sprintf(workflowSingleDomainMsg, ts.Name.Name, what)})
		}
	}

	return out
}
