package main

import (
	"go/token"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// checkMode Находки gocheck по одному файлу во временном проекте с профилем name (собран в бинарник — init() его
// исходника); "" — только язык и ядро
func checkMode(t *testing.T, name, rel, code string) []string {
	t.Helper()
	profile = nil
	if name != "" {
		p, ok := profiles[name]
		if !ok {
			t.Fatalf("профиль %s не собран в gocheck", name)
		}
		profile = &p
	}
	t.Cleanup(func() { profile = nil })
	root := t.TempDir()
	full := filepath.Join(root, rel)
	if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(full, []byte(code), 0o600); err != nil {
		t.Fatal(err)
	}
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, rel) {
		msgs = append(msgs, f.msg)
	}

	return msgs
}

func TestTaskArtifactRef(t *testing.T) {
	found := []struct{ name, code string }{
		{"ID в начале комментария", "package x\n\n// R15: тариф без цены не сохраняется\nvar a = 1\n"},
		{"ID в скобках в комментарии", "package x\n\n// Проверка лимита (AC2)\nvar a = 1\n"},
		{"ID с буквой", "package x\n\n// см. T3a, Th2\nvar a = 1\n"},
		{"раздел design", "package x\n\n// по design §4.2\nvar a = 1\n"},
		{"путь папки задач в строке", "package x\n\nvar a = \".jdi/tasks/ABC-1/design.md\"\n"},
		{"путь папки задач в комментарии", "package x\n\n// см. .jdi/tasks/k/design.md\nvar a = 1\n"},
		{"путь старой раскладки в комментарии", "package x\n\n// см. docs/tasks/k/design.md\nvar a = 1\n"},
		{"имя кейса теста", "package x\n\nimport \"testing\"\n\nfunc TestX(t *testing.T) {\n\tt.Run(\"T3: пустой список\", func(t *testing.T) {})\n}\n"},
		{"имя кейса с тире", "package x\n\nvar a = \"RV2 — повтор\"\n"},
		{"ID в скобках в строке", "package x\n\nvar a = \"лимит превышен (AC2)\"\n"},
		{"блочный комментарий", "package x\n\n/* Q4: решено */\nvar a = 1\n"},
	}
	for _, c := range found {
		msgs := checkMode(t, "", "internal/x/x.go", c.code)
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(task-artifact-ref-in-code)") {
			t.Errorf("%s: ждали task-artifact-ref-in-code, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, code string }{
		{"обычный комментарий", "package x\n\n// Тариф без цены не сохраняется\nvar a = 1\n"},
		{"код в обратных кавычках", "package x\n\n// Обёртка над `Manager2[R1, R2]`\nvar a = 1\n"},
		{"параметры типа", "package x\n\ntype M[R1, R2 any] struct{}\n"},
		{"строка из одного кода", "package x\n\nvar cell, model = \"A1\", \"T800\"\n"},
		{"ключ JSON", "package x\n\nvar a = `{\"F1\":1,\"R2\":\"x\"}`\n"},
		{"ID в тексте строки", "package x\n\nvar a = \"SubTest A1 и модель P2 включены\"\n"},
		{"имя алгоритма", "package x\n\n// подпись AWS4-ECDSA-P256-SHA256, адрес %F0%9F\nvar a = 1\n"},
		{"путь поля", "package x\n\n// поле V.F2 ответа\nvar a = 1\n"},
		{"без цифр", "package x\n\n// P2P-перевод, T-шка, AC-адаптер\nvar a = 1\n"},
		{"общепринятое", "package x\n\n// формат A4, кеш L2\nvar a = 1\n"},
		{"тег поля", "package x\n\ntype R struct {\n\tA string `json:\"T3: x\"`\n}\n"},
		{"импорт", "package x\n\nimport _ \"example.com/docs/tasks/x\"\n"},
		{"сырая строка с меткой", "package x\n\nvar q = `T3: SELECT 1`\n"},
	}
	for _, c := range clean {
		if msgs := checkMode(t, "", "internal/x/x.go", c.code); len(msgs) != 0 {
			t.Errorf("%s: ждали 0 находок, получили %v", c.name, msgs)
		}
	}
}

// checkFiles Находки gocheck по файлу rel во временном проекте из files (путь → код), без профиля
func checkFiles(t *testing.T, rel string, files map[string]string) []string {
	t.Helper()
	root := t.TempDir()
	for path, code := range files {
		full := filepath.Join(root, path)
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

func TestTaskArtifactRefFixtures(t *testing.T) {
	t.Cleanup(func() { setArtifactPrefixes(artifactPrefixes) })
	setArtifactPrefixes(append(artifactPrefixes, "S", "DEF-"))
	const rel, stub = "internal/x/x_test.go", "internal/testsupport/stub/dataset.go"
	cases := []struct {
		name, rel string
		files     map[string]string
		found     bool
	}{
		{"спринт — часть имени константы", rel, map[string]string{
			rel: "package x\n\nconst sprintS1 uint = 31\n\n// со спринтами S1 (закрыт)\nvar a = sprintS1\n"}, false},
		{"ключ задачи — строка данных в другом тесте пакета", rel, map[string]string{
			rel:                    "package x\n\n// задача DEF-5 проекта другой связи\nvar a = 1\n",
			"internal/x/y_test.go": "package x\n\nvar key = \"DEF-5\"\n"}, false},
		{"спринт в данных обвязки тестов", stub, map[string]string{
			stub: "package stub\n\n// спринты S1 (closed), S2 (active)\nvar names = []string{\"S1\", \"S2\"}\n"}, false},
		{"спринт в фикстуре, встроенной через go:embed", stub, map[string]string{
			stub: "package stub\n\nimport \"embed\"\n\n//go:embed fixtures/*.json\nvar fixtures embed.FS\n\n" +
				"// спринты S1 (closed), S2 (active)\nvar a = 1\n",
			"internal/testsupport/stub/fixtures/a.json": `{"sprints":[{"name":"S1"},{"name":"S2"}]}`}, false},
		{"ID без фикстуры в пакете", rel, map[string]string{
			rel: "package x\n\nconst sprintS1 = 1\n\n// S5: спринт закрывается\nvar a = sprintS1\n"}, true},
		{"имя подтеста — не фикстура", rel, map[string]string{
			rel: "package x\n\nimport \"testing\"\n\nfunc TestX(t *testing.T) {\n\tt.Run(\"T3\", func(t *testing.T) {})\n" +
				"\tt.Run(\"T3: пустой список\", func(t *testing.T) {})\n}\n"}, true},
		{"тест по пункту задачи — не фикстура", rel, map[string]string{
			rel: "package x\n\nimport \"testing\"\n\n// T3: просроченный токен\nfunc TestT3_Expired(t *testing.T) {}\n"}, true},
		{"имя случая табличного теста — не фикстура", rel, map[string]string{
			rel: "package x\n\n// T3: пустой список\nvar cases = []struct{ name string }{{name: \"T3\"}}\n"}, true},
		{"поле Name именованной фикстуры — фикстура", rel, map[string]string{
			rel: "package x\n\ntype sprint struct{ Name string }\n\n// спринт S1 (закрыт)\nvar s = []sprint{{Name: \"S1\"}}\n"}, false},
		{"фикстура через go:embed all:", stub, map[string]string{
			stub: "package stub\n\nimport \"embed\"\n\n//go:embed all:fixtures\nvar fixtures embed.FS\n\n" +
				"// спринт S1 (closed)\nvar a = 1\n",
			"internal/testsupport/stub/fixtures/a.json": `{"sprints":[{"name":"S1"}]}`}, false},
		{"фикстура теста не прикрывает код пакета", "internal/x/x.go", map[string]string{
			"internal/x/x.go": "package x\n\n// S1: спринт закрывается\nvar a = 1\n",
			rel:               "package x\n\nvar key = \"S1\"\n"}, true},
		{"фикстура другого пакета", rel, map[string]string{
			rel:                    "package x\n\n// задача DEF-5 проекта другой связи\nvar a = 1\n",
			"internal/y/y_test.go": "package y\n\nvar key = \"DEF-5\"\n"}, true},
		{"ID внутри имени без границы camelCase", rel, map[string]string{
			rel: "package x\n\nconst rS1x = 1\n\n// S1: спринт закрывается\nvar a = rS1x\n"}, true},
	}
	for _, c := range cases {
		msgs := checkFiles(t, c.rel, c.files)
		if c.found && (len(msgs) != 1 || !strings.Contains(msgs[0], "(task-artifact-ref-in-code)")) {
			t.Errorf("%s: ждали task-artifact-ref-in-code, получили %v", c.name, msgs)
		}
		if !c.found && len(msgs) != 0 {
			t.Errorf("%s: ждали 0 находок, получили %v", c.name, msgs)
		}
	}
}

func TestTaskArtifactRefProjectPrefixes(t *testing.T) {
	project := t.TempDir()
	design := "# Design\n\n| ID | Вызов |\n|---|---|\n| E6 | бронь |\n| E7 | снятие |\n\n- **K1** решение\n- **K2** решение\n" +
		"| ORD-13 | кейс |\n| ORD-14 | кейс |\n| X1 | один пункт |\n"
	tasks := filepath.Join(project, ".jdi", "tasks", "fuel")
	if err := os.MkdirAll(tasks, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(tasks, "design.md"), []byte(design), 0o600); err != nil {
		t.Fatal(err)
	}
	// сервис — вложенный каталог проекта: .jdi/tasks/ ищется вверх, свой .jdi/tasks/ сервиса только с логами проверок пропускается
	logs := filepath.Join(project, "service", ".jdi", "tasks", "fuel")
	if err := os.MkdirAll(logs, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(logs, "checks-files-1.log"), []byte("| E1 |\n| E2 |\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	got := strings.Join(taskPrefixes(filepath.Join(project, "service")), ",")
	if got != "E,K,ORD-" {
		t.Fatalf("префиксы проекта: ждали E,K,ORD-, получили %s", got)
	}
	if p := taskPrefixes(t.TempDir()); len(p) != 0 {
		t.Fatalf("без папки задач: ждали без префиксов, получили %v", p)
	}
	old := t.TempDir()
	if err := os.MkdirAll(filepath.Join(old, "docs", "tasks", "fuel"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(old, "docs", "tasks", "fuel", "design.md"), []byte(design), 0o600); err != nil {
		t.Fatal(err)
	}
	if p := taskPrefixes(old); len(p) != 0 {
		t.Fatalf("старая раскладка не читается: ждали без префиксов, получили %v", p)
	}
	t.Cleanup(func() { setArtifactPrefixes(artifactPrefixes) })
	if msgs := checkMode(t, "", "internal/x/x.go", "package x\n\n// повтор E6 после 500\nvar a = 1\n"); len(msgs) != 0 {
		t.Errorf("без префиксов проекта E6 не ссылка: получили %v", msgs)
	}
	setArtifactPrefixes(append(artifactPrefixes, "E", "K", "ORD-"))
	for _, code := range []string{
		"package x\n\n// повтор E6 после 500\nvar a = 1\n",
		"package x\n\n// окно брони (K11)\nvar a = 1\n",
		"package x\n\nvar a = \"ORD-13: заказ отменён\"\n",
	} {
		if msgs := checkMode(t, "", "internal/x/x.go", code); len(msgs) != 1 || !strings.Contains(msgs[0], "(task-artifact-ref-in-code)") {
			t.Errorf("%q: ждали task-artifact-ref-in-code, получили %v", code, msgs)
		}
	}
	for _, code := range []string{
		"package x\n\n// бакет S3, кластер K8s, тесты E2E\nvar a = 1\n",
		"package x\n\n// пункт X1\nvar a = 1\n",
	} {
		if msgs := checkMode(t, "", "internal/x/x.go", code); len(msgs) != 0 {
			t.Errorf("%q: ждали 0 находок, получили %v", code, msgs)
		}
	}
}

func TestStatePointerReturned(t *testing.T) {
	const entity = "package tariff\n\nimport \"time\"\n\ntype Tariff struct {\n\tName       string\n\tarchivedAt *time.Time\n\tlimit      *int64\n\tisActive   bool\n\tparent     *Tariff\n}\n\n" +
		"func RestoreTariff(fields Tariff) *Tariff {\n\treturn &fields\n}\n\n"
	found := []struct{ name, code string }{
		{"поле-указатель на тип другого пакета", entity + "func (t *Tariff) ArchivedAt() *time.Time {\n\treturn t.archivedAt\n}\n"},
		{"поле-указатель на встроенный тип", entity + "func (t *Tariff) Limit() *int64 {\n\treturn t.limit\n}\n"},
		{"после проверки на nil", entity + "func (t *Tariff) ArchivedAt() *time.Time {\n\tif t == nil {\n\t\treturn nil\n\t}\n\n\treturn t.archivedAt\n}\n"},
		{"адрес поля-значения", entity + "func (t *Tariff) Active() *bool {\n\treturn &t.isActive\n}\n"},
		{"в скобках", entity + "func (t *Tariff) Active() *bool {\n\treturn (&t.isActive)\n}\n"},
		{"получатель по значению, поле-указатель", entity + "func (t Tariff) ArchivedAt() *time.Time {\n\treturn t.archivedAt\n}\n"},
	}
	for _, c := range found {
		msgs := checkMode(t, "", "internal/domains/billing/tariff/entity.go", c.code)
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(state-pointer-returned)") {
			t.Errorf("%s: ждали state-pointer-returned, получили %v", c.name, msgs)
		}
	}
	const noRestore = "package tariff\n\nimport \"time\"\n\ntype Service struct {\n\tclock *time.Location\n}\n\nfunc (s *Service) Location() *time.Location {\n\treturn s.clock\n}\n"
	clean := []struct{ name, rel, code string }{
		{"копия значения", "internal/domains/billing/tariff/entity.go", entity + "func (t *Tariff) ArchivedAt() *time.Time {\n\tif t.archivedAt == nil {\n\t\treturn nil\n\t}\n\tv := *t.archivedAt\n\n\treturn &v\n}\n"},
		{"значение поля", "internal/domains/billing/tariff/entity.go", entity + "func (t *Tariff) IsActive() bool {\n\treturn t.isActive\n}\n"},
		{"адрес поля у получателя по значению", "internal/domains/billing/tariff/entity.go", entity + "func (t Tariff) Active() *bool {\n\treturn &t.isActive\n}\n"},
		{"указатель на тип своего пакета", "internal/domains/billing/tariff/entity.go", entity + "func (t *Tariff) Parent() *Tariff {\n\treturn t.parent\n}\n"},
		{"неэкспортируемый метод", "internal/domains/billing/tariff/entity.go", entity + "func (t *Tariff) archived() *time.Time {\n\treturn t.archivedAt\n}\n"},
		{"замыкание", "internal/domains/billing/tariff/entity.go", entity + "func (t *Tariff) Archived() func() *time.Time {\n\treturn func() *time.Time { return t.archivedAt }\n}\n"},
		{"тип без Restore — не сущность", "internal/domains/billing/tariff/service.go", noRestore},
		{"вне домена", "internal/infrastructure/postgres/tariff.go", entity + "func (t *Tariff) ArchivedAt() *time.Time {\n\treturn t.archivedAt\n}\n"},
		{"тест домена", "internal/domains/billing/tariff/entity_test.go", entity + "func (t *Tariff) ArchivedAt() *time.Time {\n\treturn t.archivedAt\n}\n"},
	}
	for _, c := range clean {
		if msgs := checkMode(t, "", c.rel, c.code); len(msgs) != 0 {
			t.Errorf("%s: не находка, получили %v", c.name, msgs)
		}
	}
}

func TestErrorNotWrapped(t *testing.T) {
	const head = "package tariff\n\nimport (\n\t\"context\"\n\t\"database/sql\"\n\t\"fmt\"\n\n\t\"github.com/golang-jwt/jwt/v5\"\n\t\"gorm.io/gorm\"\n\n\t\"example.com/svc/pkg/sqldb\"\n)\n\n" +
		"type repo struct {\n\tdb  *gorm.DB\n\tsql *sql.DB\n}\n\n"
	const rel = "internal/infrastructure/postgres/billing/tariff/repository.go"
	found := []struct{ name, code string }{
		{"поле .Error цепочки GORM", "func (r *repo) A(ctx context.Context, m any) error {\n\treturn r.db.WithContext(ctx).Create(m).Error\n}\n"},
		{"поле .Error через переменную", "func (r *repo) A(ctx context.Context, m any) error {\n\tresult := r.db.WithContext(ctx).Create(m)\n\n\treturn result.Error\n}\n"},
		{"err из .Error в if", "func (r *repo) A(ctx context.Context, m any) error {\n\tif err := r.db.WithContext(ctx).Create(m).Error; err != nil {\n\t\treturn err\n\t}\n\n\treturn nil\n}\n"},
		{"err метода драйвера", "func (r *repo) A(ctx context.Context) (int, error) {\n\tvar n int\n\terr := r.sql.QueryRowContext(ctx, \"select 1\").Scan(&n)\n\n\treturn n, err\n}\n"},
		{"вызов функции чужого пакета", "func (r *repo) A(s string) error {\n\t_, err := jwt.Parse(s, nil)\n\tif err != nil {\n\t\treturn err\n\t}\n\n\treturn nil\n}\n"},
		{"прямой возврат вызова", "func (r *repo) A(rows *sql.Rows) error {\n\treturn rows.Err()\n}\n"},
		{"в замыкании", "func (r *repo) A(ctx context.Context, m any) error {\n\treturn r.run(func() error {\n\t\treturn r.db.Create(m).Error\n\t})\n}\n\nfunc (r *repo) run(fn func() error) error {\n\treturn fn()\n}\n"},
	}
	for _, c := range found {
		msgs := checkMode(t, "", rel, head+c.code)
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(error-not-wrapped)") {
			t.Errorf("%s: ждали error-not-wrapped, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, rel, code string }{
		{"обёрнуто %w", rel, "func (r *repo) A(ctx context.Context, id int, m any) error {\n\tif err := r.db.WithContext(ctx).Create(m).Error; err != nil {\n\t\treturn fmt.Errorf(\"create tariff failed (tariff_id=%d): %w\", id, err)\n\t}\n\n\treturn nil\n}\n"},
		{"переприсвоено обёрткой", rel, "func (r *repo) A(m any) error {\n\terr := r.db.Create(m).Error\n\tif err != nil {\n\t\terr = fmt.Errorf(\"create tariff: %w\", err)\n\t}\n\n\treturn err\n}\n"},
		{"метод этого пакета", rel, "func (r *repo) A(m any) error {\n\treturn r.save(m)\n}\n\nfunc (r *repo) save(m any) error {\n\treturn fmt.Errorf(\"save: %w\", r.db.Create(m).Error)\n}\n"},
		{"пакет своего модуля", rel, "func (r *repo) A(ctx context.Context) error {\n\treturn sqldb.RunInTx(ctx, r.sql, nil)\n}\n"},
		{"ошибка-параметр", rel, "func (r *repo) A(err error) error {\n\treturn err\n}\n"},
		{"конструктор ошибки", rel, "func (r *repo) A() error {\n\treturn sql.ErrNoRows\n}\n\nfunc (r *repo) B() error {\n\treturn fmt.Errorf(\"x\")\n}\n"},
		{"тест адаптера", "internal/infrastructure/postgres/billing/tariff/repository_test.go", "func (r *repo) A(m any) error {\n\treturn r.db.Create(m).Error\n}\n"},
		{"вне infrastructure", "internal/domains/billing/tariff/service.go", "func (r *repo) A(m any) error {\n\treturn r.db.Create(m).Error\n}\n"},
	}
	for _, c := range clean {
		if msgs := checkModule(t, c.rel, head+c.code); len(msgs) != 0 {
			t.Errorf("%s: не находка, получили %v", c.name, msgs)
		}
	}
}

// checkModule Находки gocheck по одному файлу во временном проекте с go.mod модуля example.com/svc (без правил gosdk)
func checkModule(t *testing.T, rel, code string) []string {
	t.Helper()
	root := t.TempDir()
	if err := os.WriteFile(filepath.Join(root, "go.mod"), []byte("module example.com/svc\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	full := filepath.Join(root, rel)
	if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(full, []byte(code), 0o600); err != nil {
		t.Fatal(err)
	}
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, rel) {
		msgs = append(msgs, f.msg)
	}

	return msgs
}

func TestErrorNotWrappedScopes(t *testing.T) {
	const head = "package tariff\n\nimport (\n\t\"context\"\n\n\tpkgerrors \"github.com/pkg/errors\"\n\t\"google.golang.org/grpc/status\"\n\t\"gorm.io/gorm\"\n)\n\n" +
		"type repo struct {\n\tdb    *gorm.DB\n\tother Finder\n}\n\n"
	const rel = "internal/infrastructure/postgres/billing/tariff/repository.go"
	found := []struct{ name, code string }{
		{"var err = .Error", "func (r *repo) A(m any) error {\n\tvar err = r.db.Create(m).Error\n\n\treturn err\n}\n"},
		{"голый return именованного результата", "func (r *repo) A(m any) (err error) {\n\terr = r.db.Create(m).Error\n\n\treturn\n}\n"},
	}
	for _, c := range found {
		msgs := checkModule(t, rel, head+c.code)
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(error-not-wrapped)") {
			t.Errorf("%s: ждали error-not-wrapped, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, rel, code string }{
		{"затенённый err в if — возвращается параметр", rel, "func (r *repo) A(m any, err error) error {\n\tif err := r.db.Create(m).Error; err != nil {\n\t\t_ = err\n\t}\n\n\treturn err\n}\n"},
		{"метод интерфейса своего модуля", rel, "func (r *repo) A(ctx context.Context, id int) error {\n\treturn r.other.Find(ctx, id)\n}\n"},
		{"Errorf и Error других пакетов — конструкторы", rel, "func (r *repo) A() error {\n\treturn pkgerrors.Errorf(\"x\")\n}\n\nfunc (r *repo) B() error {\n\treturn status.Error(0, \"x\")\n}\n"},
		{"сгенерированный файл", "internal/infrastructure/postgres/billing/tariff/mocks/repo.go", "// Code generated by mockery. DO NOT EDIT.\n\n" + head + "func (r *repo) A(m any) error {\n\treturn r.db.Create(m).Error\n}\n"},
	}
	for _, c := range clean {
		msgs := checkModuleWith(t, c.rel, head+c.code, map[string]string{
			"internal/domains/billing/tariff/ports.go": "package tariff\n\nimport \"context\"\n\ntype Finder interface {\n\tFind(ctx context.Context, id int) error\n}\n",
		})
		if len(msgs) != 0 {
			t.Errorf("%s: не находка, получили %v", c.name, msgs)
		}
	}
}

// checkModuleWith — checkModule с другими файлами модуля (путь → код)
func checkModuleWith(t *testing.T, rel, code string, others map[string]string) []string {
	t.Helper()
	root := t.TempDir()
	files := map[string]string{"go.mod": "module example.com/svc\n", rel: code}
	for p, c := range others {
		files[p] = c
	}
	for p, c := range files {
		full := filepath.Join(root, p)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(full, []byte(c), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, rel) {
		msgs = append(msgs, f.msg)
	}

	return msgs
}

func TestErrorNotWrappedOwnNames(t *testing.T) {
	const head = "package tariff\n\nimport (\n\t\"context\"\n\t\"database/sql\"\n\t\"fmt\"\n\n\t\"golang.org/x/sync/errgroup\"\n\t\"gorm.io/gorm\"\n)\n\n" +
		"type repo struct {\n\tdb   *gorm.DB\n\texec func(ctx context.Context) error\n}\n\n"
	const rel = "internal/infrastructure/postgres/billing/tariff/repository.go"
	others := map[string]string{"pkg/config/config.go": "package config\n\ntype Env struct{}\n\nfunc (e *Env) Err() error {\n\treturn nil\n}\n"}
	found := []struct{ name, code string }{
		{"метод структуры другого пакета модуля не прячет внешний вызов", "func (r *repo) A(rows *sql.Rows) error {\n\treturn rows.Err()\n}\n"},
		{"ошибка внутри if err != nil", "func (r *repo) A(rows *sql.Rows) error {\n\terr := rows.Err()\n\tif err != nil {\n\t\treturn err\n\t}\n\n\treturn nil\n}\n"},
	}
	for _, c := range found {
		msgs := checkModuleWith(t, rel, head+c.code, others)
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(error-not-wrapped)") {
			t.Errorf("%s: ждали error-not-wrapped, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, code string }{
		{"поле с типом функции", "func (r *repo) A(ctx context.Context) error {\n\treturn r.exec(ctx)\n}\n"},
		{"errgroup.Wait", "func (r *repo) A(g *errgroup.Group) error {\n\treturn g.Wait()\n}\n"},
		{"транзакция GORM", "func (r *repo) A(m any) error {\n\treturn r.db.Transaction(func(tx *gorm.DB) error {\n\t\tif err := tx.Create(m).Error; err != nil {\n\t\t\treturn fmt.Errorf(\"create: %w\", err)\n\t\t}\n\n\t\treturn nil\n\t})\n}\n"},
		{"return после if err != nil { return … }", "func (r *repo) A(rows *sql.Rows) error {\n\terr := rows.Err()\n\tif err != nil {\n\t\treturn fmt.Errorf(\"rows: %w\", err)\n\t}\n\n\treturn err\n}\n"},
	}
	for _, c := range clean {
		if msgs := checkModuleWith(t, rel, head+c.code, others); len(msgs) != 0 {
			t.Errorf("%s: не находка, получили %v", c.name, msgs)
		}
	}
}

func TestSecretAndErrorText(t *testing.T) {
	cases := []struct {
		name, rel, code, tag string
	}{
		{"токен склейкой литералов", "internal/infrastructure/x/n.go", "package x\n\nconst partnerToken = \"pbk_live_\" + \"4f9a2c7e81d34b6a\"\n", "(hardcoded-secret)"},
		{"пароль переменной", "internal/x/c.go", "package x\n\nvar dbPassword = \"Sup3rSecretPassw0rd\"\n", "(hardcoded-secret)"},
		{"текст ошибки через ==", "internal/x/w.go", "package x\n\nfunc f(err error) bool {\n\treturn err.Error() == \"not found\"\n}\n", "(sentinel-compare-by-value)"},
		{"текст ошибки через strings.Contains", "internal/x/w.go", "package x\n\nimport \"strings\"\n\nfunc f(err error) bool {\n\treturn strings.Contains(err.Error(), \"not found\")\n}\n", "(sentinel-compare-by-value)"},
	}
	for _, c := range cases {
		msgs := checkMode(t, "", c.rel, c.code)
		if len(msgs) != 1 || !strings.Contains(msgs[0], c.tag) {
			t.Errorf("%s: ждали %s, получили %v", c.name, c.tag, msgs)
		}
	}
	clean := []struct{ name, rel, code string }{
		{"имя заголовка", "internal/x/h.go", "package x\n\nconst tokenHeader = \"X-Partner-Auth-Token\"\n"},
		{"ключ конфига", "internal/x/h.go", "package x\n\nconst apiKeyEnv = \"PARTNER_BILLING_API_KEY_V2\"\n"},
		{"токен в тесте", "internal/x/h_test.go", "package x\n\nconst token = \"pbk_live_4f9a2c7e81d34b6a\"\n"},
		{"сверка текста в тесте", "internal/x/w_test.go", "package x\n\nfunc f(err error) bool {\n\treturn err.Error() == \"x\"\n}\n"},
		{"errors.Is", "internal/x/w.go", "package x\n\nimport \"errors\"\n\nvar errX = errors.New(\"x\")\n\nfunc f(err error) bool {\n\treturn errors.Is(err, errX)\n}\n"},
	}
	for _, c := range clean {
		if msgs := checkMode(t, "", c.rel, c.code); len(msgs) != 0 {
			t.Errorf("%s: ждали чисто, получили %v", c.name, msgs)
		}
	}
}

func TestMapperGoroutineSwagger(t *testing.T) {
	cases := []struct{ rel, code, tag string }{
		{"internal/infrastructure/x/mapper.go", "package x\n\nfunc f(in *T) *U {\n\treturn &U{ID: in.ID}\n}\n", "mapper-missing-nil-check"},
		{"internal/infrastructure/x/mapper.go", "package x\n\nfunc f(in *T) *U {\n\tif in == nil {\n\t\treturn nil\n\t}\n\n\treturn &U{ID: in.ID}\n}\n", ""},
		{"internal/workflows/x/y/a.go", "package y\n\nfunc f() {\n\tgo func() {}()\n}\n", "unbounded-goroutines"},
		{"internal/workflows/x/y/a.go", "package y\n\nfunc f(xs []int) {\n\tfor range xs {\n\t\tgo g()\n\t}\n}\n", "unbounded-goroutines"},
		{"internal/workflows/x/y/a.go", "package y\n\nfunc f() {\n\tgo func() {\n\t\tdefer func() { _ = recover() }()\n\t}()\n}\n", ""},
		{"internal/workflows/x/y/a.go", "package y\n\nfunc f() {\n\tgo g()\n}\n\nfunc g() {}\n", "unbounded-goroutines"},
		{"internal/workflows/x/y/a.go", "package y\n\nfunc f() {\n\tgo g()\n}\n\nfunc g() {\n\tdefer func() { _ = recover() }()\n}\n", ""},
		{"internal/domains/x/y/service.go", "package y\n\nfunc f() {\n\tgo g()\n}\n\nfunc g() {\n\tdefer func() { _ = recover() }()\n}\n", "hidden-async-in-service"},
		{"internal/domains/x/y/service.go", "package y\n\nimport \"sync\"\n\nfunc f() {\n\tvar wg sync.WaitGroup\n\twg.Add(1)\n\tgo func() {\n\t\tdefer wg.Done()\n\t\tdefer func() { _ = recover() }()\n\t}()\n\twg.Wait()\n}\n", ""},
		{"internal/entrypoints/a/http/b/handler.go", "package b\n\n// V\n//\t@Router /x/{id} [get]\nfunc V() {}\n", "swagger-status-mismatch"},
		{"internal/entrypoints/a/http/b/handler.go", "package b\n\n// V\n//\t@Failure 404\n//\t@Router /x/{id} [get]\nfunc V() {}\n", ""},
	}
	for _, c := range cases {
		msgs := checkMode(t, "", c.rel, c.code)
		if c.tag == "" && len(msgs) != 0 || c.tag != "" && (len(msgs) != 1 || !strings.Contains(msgs[0], "("+c.tag+")")) {
			t.Errorf("ждали %q, получили %v\n%s", c.tag, msgs, c.code)
		}
	}
}

func TestFileNamedByAbstraction(t *testing.T) {
	for _, name := range []string{"types.go", "const.go", "constants.go", "consts.go", "utils.go", "helpers.go", "common.go", "misc.go"} {
		msgs := checkMode(t, "", "internal/domains/billing/tariff/"+name, "package tariff\n")
		if len(msgs) != 1 || !strings.Contains(msgs[0], "(file-named-by-abstraction)") {
			t.Errorf("%s: ждали file-named-by-abstraction, получили %v", name, msgs)
		}
	}
	for _, name := range []string{"enum.go", "dto.go", "entity.go", "tariff_enum.go"} {
		if msgs := checkMode(t, "", "internal/domains/billing/tariff/"+name, "package tariff\n"); len(msgs) != 0 {
			t.Errorf("%s: не абстракция, получили %v", name, msgs)
		}
	}
}

func TestLoopCalls(t *testing.T) {
	head := "package x\n\nimport (\n\t\"context\"\n\t\"database/sql\"\n\t\"net/http\"\n)\n\n" +
		"type OrderRepository interface {\n\tFind(ctx context.Context, id int) error\n\tFindByIDs(ctx context.Context, ids []int) error\n\tSignIn(ctx context.Context, id int) error\n}\n\n" +
		"type Service struct {\n\torders OrderRepository\n\tdb     *sql.DB\n\thttp   *http.Client\n\tjobs   <-chan int\n}\n\n"
	found := []struct{ name, body, tag string }{
		{"репозиторий-поле в range", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor _, id := range ids {\n\t\t_ = s.orders.Find(ctx, id)\n\t}\n}\n", "(n-plus-one-query)"},
		{"параметр-репозиторий во вложенном if", "func F(ctx context.Context, r OrderRepository, ids []int) {\n\tfor i := 0; i < len(ids); i++ {\n\t\tif ids[i] > 0 {\n\t\t\t_ = r.Find(ctx, ids[i])\n\t\t}\n\t}\n}\n", "(n-plus-one-query)"},
		{"sql.DB QueryRowContext", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor _, id := range ids {\n\t\t_ = s.db.QueryRowContext(ctx, \"q\", id)\n\t}\n}\n", "(n-plus-one-query)"},
		{"http.Client Do", "func (s *Service) F(reqs []*http.Request) {\n\tfor _, r := range reqs {\n\t\t_, _ = s.http.Do(r)\n\t}\n}\n", "(external-call-in-loop)"},
		{"http.Get", "func F(urls []string) {\n\tfor _, u := range urls {\n\t\t_, _ = http.Get(u)\n\t}\n}\n", "(external-call-in-loop)"},
		{"SignIn — не пакетный метод", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor _, id := range ids {\n\t\t_ = s.orders.SignIn(ctx, id)\n\t}\n}\n", "(n-plus-one-query)"},
		{"entry — не цикл повторов", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor entry := 0; entry < len(ids); entry++ {\n\t\t_ = s.orders.Find(ctx, ids[entry])\n\t}\n}\n", "(n-plus-one-query)"},
		{"цикл в замыкании", "func F(ctx context.Context, ids []int, tx func(func(r OrderRepository))) {\n\ttx(func(r OrderRepository) {\n\t\tfor _, id := range ids {\n\t\t\t_ = r.Find(ctx, id)\n\t\t}\n\t})\n}\n", "(n-plus-one-query)"},
	}
	for _, c := range found {
		var msgs []string
		for _, m := range checkMode(t, "", "internal/x/x.go", head+c.body) {
			if !strings.HasSuffix(m, "(external-call-without-timeout)") { // http.Get — ещё и клиент без таймаута, TestClientNoTimeout
				msgs = append(msgs, m)
			}
		}
		if len(msgs) != 1 || !strings.HasSuffix(msgs[0], c.tag) {
			t.Errorf("%s: ждали %s, получили %v", c.name, c.tag, msgs)
		}
	}
	clean := []struct{ name, body string }{
		{"вызов до цикла", "func (s *Service) F(ctx context.Context, ids []int) {\n\t_ = s.orders.FindByIDs(ctx, ids)\n\t_ = s.orders.Find(ctx, 1)\n\tfor range ids {\n\t}\n}\n"},
		{"пакетный метод в цикле", "func (s *Service) F(ctx context.Context, pages [][]int) {\n\tfor _, p := range pages {\n\t\t_ = s.orders.FindByIDs(ctx, p)\n\t}\n}\n"},
		{"range по литералу", "func (s *Service) F(ctx context.Context) {\n\tfor _, id := range []int{1, 2} {\n\t\t_ = s.orders.Find(ctx, id)\n\t}\n}\n"},
		{"один проход: break", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor _, id := range ids {\n\t\t_ = s.orders.Find(ctx, id)\n\n\t\tbreak\n\t}\n}\n"},
		{"goroutine в цикле", "func (s *Service) F(ctx context.Context, ids []int) {\n\tfor _, id := range ids {\n\t\tgo func() { _ = s.orders.Find(ctx, id) }()\n\t}\n}\n"},
		{"страницы: for {} до неполной пачки", "func (s *Service) F(ctx context.Context) {\n\tfor {\n\t\tif s.orders.Find(ctx, 1) != nil {\n\t\t\treturn\n\t\t}\n\t}\n}\n"},
		{"цикл повторов", "func (s *Service) F(r *http.Request) {\n\tfor attempt := 1; attempt <= 3; attempt++ {\n\t\t_, _ = s.http.Do(r)\n\t}\n}\n"},
		{"воркер читает канал-поле", "func (s *Service) F(ctx context.Context) {\n\tfor id := range s.jobs {\n\t\t_ = s.orders.Find(ctx, id)\n\t}\n}\n"},
		{"воркер читает канал-параметр", "func F(ctx context.Context, r OrderRepository, in chan int) {\n\tfor id := range in {\n\t\t_ = r.Find(ctx, id)\n\t}\n}\n"},
		{"страницы по индексу", "func (s *Service) F(ctx context.Context, total int) {\n\tfor page := 1; page <= total; page++ {\n\t\t_ = s.orders.Find(ctx, page)\n\t}\n}\n"},
		{"смещение страниц", "func (s *Service) F(r *http.Request, total int) {\n\tfor offset := 0; offset < total; offset += 100 {\n\t\t_, _ = s.http.Do(r)\n\t}\n}\n"},
		{"подготовленный Stmt в цикле", "func F(ctx context.Context, stmt *sql.Stmt, ids []int) {\n\tfor _, id := range ids {\n\t\t_, _ = stmt.ExecContext(ctx, id)\n\t}\n}\n"},
		{"sql Prepare не запрос", "func (s *Service) F(qs []string) {\n\tfor _, q := range qs {\n\t\t_, _ = s.db.Prepare(q)\n\t}\n}\n"},
	}
	for _, c := range clean {
		for _, m := range checkMode(t, "", "internal/x/x.go", head+c.body) {
			if strings.Contains(m, "-in-loop)") || strings.Contains(m, "(n-plus-one-query)") {
				t.Errorf("%s: лишний кандидат %q", c.name, m)
			}
		}
	}
	if msgs := checkMode(t, "", "internal/x/x_test.go", head+found[0].body); len(msgs) != 0 {
		t.Errorf("тест: ждали пусто, получили %v", msgs)
	}
}

func TestClientNoTimeout(t *testing.T) {
	head := "package x\n\nimport (\n\t\"net/http\"\n\t\"time\"\n)\n\nvar _ time.Duration\n\n"
	found := []struct{ name, body string }{
		{"литерал без Timeout", "var c = &http.Client{}\n"},
		{"литерал с Transport без Timeout", "var c = http.Client{Transport: http.DefaultTransport}\n"},
		{"http.Get", "func F(u string) {\n\t_, _ = http.Get(u)\n}\n"},
		{"http.Post", "func F(u string) {\n\t_, _ = http.Post(u, \"application/json\", nil)\n}\n"},
		{"http.DefaultClient", "func F(r *http.Request) {\n\t_, _ = http.DefaultClient.Do(r)\n}\n"},
	}
	for _, c := range found {
		msgs := checkMode(t, "", "internal/x/x.go", head+c.body)
		if len(msgs) != 1 || !strings.HasSuffix(msgs[0], "(external-call-without-timeout)") {
			t.Errorf("%s: ждали external-call-without-timeout, получили %v", c.name, msgs)
		}
	}
	clean := []struct{ name, body string }{
		{"литерал с Timeout", "var c = &http.Client{Timeout: 5 * time.Second}\n"},
		{"Do у своего клиента", "func F(c *http.Client, r *http.Request) {\n\t_, _ = c.Do(r)\n}\n"},
		{"тип в поле", "type S struct {\n\tc *http.Client\n}\n"},
		{"запрос, не клиент", "func F(u string) (*http.Request, error) {\n\treturn http.NewRequest(http.MethodGet, u, nil)\n}\n"},
	}
	for _, c := range clean {
		if msgs := checkMode(t, "", "internal/x/x.go", head+c.body); len(msgs) != 0 {
			t.Errorf("%s: ждали пусто, получили %v", c.name, msgs)
		}
	}
	if msgs := checkMode(t, "", "internal/x/x_test.go", head+found[0].body); len(msgs) != 0 {
		t.Errorf("тест: ждали пусто, получили %v", msgs)
	}
}

func TestExportedDTO(t *testing.T) {
	root := t.TempDir()
	write := func(rel, code string) {
		full := filepath.Join(root, rel)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(full, []byte(code), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	write("go.mod", "module example.com/x\n\ngo 1.22\n")
	write("internal/entrypoints/a/request.go", "package a\n\ntype ZzRequest struct{}\n\ntype UsedResponse struct{}\n\ntype Helper struct{}\n")
	write("internal/entrypoints/a/request_test.go", "package a_test\n\nimport \"example.com/x/internal/entrypoints/a\"\n\nvar _ a.ZzRequest\n")
	write("internal/app/use.go", "package app\n\nimport ep \"example.com/x/internal/entrypoints/a\"\n\nvar _ ep.UsedResponse\n")
	var msgs []string
	for _, f := range checkFile(token.NewFileSet(), root, "internal/entrypoints/a/request.go") {
		msgs = append(msgs, f.msg)
	}
	if len(msgs) != 1 || !strings.Contains(msgs[0], "ZzRequest") || !strings.HasSuffix(msgs[0], "(exported-internal-type)") {
		t.Errorf("ждали одну находку ZzRequest (его внешний тест — не другой пакет), получили %v", msgs)
	}
}

// checkProject Находки gocheck по файлу rel во временном проекте из files (путь → код), без профиля
func checkProject(t *testing.T, files map[string]string, rel string) []string {
	t.Helper()
	profile = nil
	root := t.TempDir()
	for p, code := range files {
		full := filepath.Join(root, p)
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

func TestSharedFreeFunc(t *testing.T) {
	const rel = "internal/infrastructure/x/repository.go"
	head := "package x\n\ntype Repository struct{}\n\n"
	twoCallers := "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc (r *Repository) B() string {\n\treturn key(2)\n}\n\n"
	cases := []struct {
		name  string
		files map[string]string
		want  bool
	}{
		{"два метода вызывают свободную функцию", map[string]string{rel: head + twoCallers + "func key(id int) string {\n\treturn \"\"\n}\n"}, true},
		{"вызов из соседнего файла пакета", map[string]string{
			rel:                              head + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n",
			"internal/infrastructure/x/b.go": "package x\n\nfunc other() string {\n\treturn key(2)\n}\n"}, true},
		{"приватный шаг одного метода", map[string]string{rel: head + "func (r *Repository) A() string {\n\treturn key(1) + key(2)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n"}, false},
		{"вызовы из тестов не считаются", map[string]string{
			rel:                                   head + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n",
			"internal/infrastructure/x/x_test.go": "package x\n\nfunc helper() string {\n\treturn key(2)\n}\n"}, false},
		{"конструктор new…", map[string]string{rel: head + "func (r *Repository) A() *Repository {\n\treturn newRepository()\n}\n\nfunc (r *Repository) B() *Repository {\n\treturn newRepository()\n}\n\nfunc newRepository() *Repository {\n\treturn &Repository{}\n}\n"}, false},
		{"функция-опция with…", map[string]string{rel: head + "func (r *Repository) A() int {\n\treturn withLimit(1)\n}\n\nfunc (r *Repository) B() int {\n\treturn withLimit(2)\n}\n\nfunc withLimit(n int) int {\n\treturn n\n}\n"}, false},
		{"экспортируемая функция в internal/ — не исключение", map[string]string{rel: head + "func (r *Repository) A() bool {\n\treturn IsKey(1)\n}\n\nfunc (r *Repository) B() bool {\n\treturn IsKey(2)\n}\n\nfunc IsKey(id int) bool {\n\treturn id > 0\n}\n"}, true},
		{"экспортируемая функция пакета pkg/ — API компонента", map[string]string{"pkg/x/x.go": head + "func (r *Repository) A() bool {\n\treturn IsKey(1)\n}\n\nfunc (r *Repository) B() bool {\n\treturn IsKey(2)\n}\n\nfunc IsKey(id int) bool {\n\treturn id > 0\n}\n"}, false},
		{"withdraw — не функция-опция", map[string]string{rel: head + "func (r *Repository) A() int {\n\treturn withdraw(1)\n}\n\nfunc (r *Repository) B() int {\n\treturn withdraw(2)\n}\n\nfunc withdraw(n int) int {\n\treturn n\n}\n"}, true},
		{"параметр-функция с тем же именем затеняет функцию пакета", map[string]string{rel: head + "func (r *Repository) B(key func(int) string) string {\n\treturn key(1)\n}\n\n" + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n"}, false},
		{"локальная переменная с тем же именем затеняет функцию пакета", map[string]string{rel: head + "func (r *Repository) B() string {\n\tkey := func(int) string { return \"\" }\n\n\treturn key(2)\n}\n\n" + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n"}, false},
		{"файл вне текущей сборки не считается", map[string]string{rel: head + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n",
			"internal/infrastructure/x/b.go": "//go:build ignore\n\npackage x\n\nfunc other() string {\n\treturn key(2)\n}\n"}, false},
		{"сгенерированный файл не считается", map[string]string{rel: head + "func (r *Repository) A() string {\n\treturn key(1)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n",
			"internal/infrastructure/x/b.go": "// Code generated by zz. DO NOT EDIT.\n\npackage x\n\nfunc other() string {\n\treturn key(2)\n}\n"}, false},
		{"файл без методов", map[string]string{rel: "package x\n\nfunc a() string {\n\treturn key(1)\n}\n\nfunc b() string {\n\treturn key(2)\n}\n\nfunc key(id int) string {\n\treturn \"\"\n}\n"}, false},
		{"рекурсия — не второй вызывающий", map[string]string{rel: head + "func (r *Repository) A() int {\n\treturn depth(3)\n}\n\nfunc depth(n int) int {\n\tif n == 0 {\n\t\treturn 0\n\t}\n\n\treturn depth(n - 1)\n}\n"}, false},
	}
	for _, c := range cases {
		got, file := false, rel
		if _, ok := c.files[file]; !ok {
			file = "pkg/x/x.go"
		}
		for _, m := range checkProject(t, c.files, file) {
			got = got || strings.HasSuffix(m, "(free-function-over-type)")
		}
		if got != c.want {
			t.Errorf("%s: ждали free-function-over-type=%v", c.name, c.want)
		}
	}
}

func TestSpeculativeGenerality(t *testing.T) {
	const port = "internal/domains/x/pricer.go"
	iface := "package x\n\ntype pricer interface {\n\tPrice() int\n}\n"
	impl := func(pkg string) string {
		return "package " + pkg + "\n\ntype Flat struct{}\n\nfunc (Flat) Price() int {\n\treturn 1\n}\n"
	}
	cases := []struct {
		name  string
		files map[string]string
		want  bool
	}{
		{"одна реализация в том же пакете", map[string]string{port: iface, "internal/domains/x/flat.go": impl("x")}, true},
		{"одна реализация в соседнем модуле того же слоя", map[string]string{port: iface, "internal/domains/y/flat.go": impl("y")}, true},
		{"фейк теста — не реализация", map[string]string{port: iface, "internal/domains/x/flat.go": impl("x"),
			"internal/domains/x/flat_test.go": "package x\n\ntype fake struct{}\n\nfunc (fake) Price() int {\n\treturn 2\n}\n"}, true},
		{"порт с реализацией в infrastructure", map[string]string{port: iface, "internal/infrastructure/x/flat.go": impl("x")}, false},
		{"две реализации", map[string]string{port: iface, "internal/domains/x/flat.go": impl("x"), "internal/infrastructure/x/flat.go": impl("x")}, false},
		{"реализации нет в модуле", map[string]string{port: iface}, false},
		{"встроенный интерфейс не разбирается", map[string]string{port: "package x\n\nimport \"io\"\n\ntype rc interface {\n\tio.Reader\n\tPrice() int\n}\n", "internal/domains/x/flat.go": impl("x")}, false},
		{"pkg/: другой пакет — другой компонент", map[string]string{"pkg/a/a.go": "package a\n\ntype pricer interface {\n\tPrice() int\n}\n", "pkg/b/flat.go": impl("b")}, false},
	}
	for _, c := range cases {
		rel := port
		if _, ok := c.files[rel]; !ok {
			rel = "pkg/a/a.go"
		}
		methodSetsCache = map[string]map[string]map[string]bool{}
		got := false
		for _, m := range checkProject(t, c.files, rel) {
			got = got || strings.HasSuffix(m, "(speculative-generality)")
		}
		if got != c.want {
			t.Errorf("%s: ждали speculative-generality=%v", c.name, c.want)
		}
	}
}

func TestWorkflowSingleDomain(t *testing.T) {
	const rel = "internal/workflows/billing/tariff/create_workflow.go"
	wf := func(imports ...string) string {
		code := "package tariff\n\n"
		for _, i := range imports {
			code += "import _ \"m/internal/domains/" + i + "\"\n"
		}

		return code + "\ntype CreateWorkflow struct{}\n"
	}
	cases := []struct {
		name  string
		files map[string]string
		want  bool
	}{
		{"один домен", map[string]string{rel: wf("billing/tariff")}, true},
		{"два модуля одного домена — один домен", map[string]string{rel: wf("billing/tariff", "billing/outbox")}, true},
		{"common домена — не домен", map[string]string{rel: wf("billing/tariff", "common/money")}, true},
		{"два домена", map[string]string{rel: wf("billing/tariff", "identity/partner")}, false},
		{"второй домен — во вспомогательном файле пакета", map[string]string{rel: wf("billing/tariff"),
			"internal/workflows/billing/tariff/partner.go": "package tariff\n\nimport _ \"m/internal/domains/identity/partner\"\n"}, false},
		{"workflow без суффикса — по методу Exec", map[string]string{rel: "package tariff\n\nimport _ \"m/internal/domains/billing/tariff\"\n\ntype Create struct{}\n\nfunc (c *Create) Exec() {}\n"}, true},
		{"менеджер транзакций с Exec — не workflow", map[string]string{rel: "package tariff\n\nimport _ \"m/internal/domains/billing/tariff\"\n\ntype TxManager struct{}\n\nfunc (m *TxManager) Exec() {}\n"}, false},
		{"тип без Exec и без суффикса — не workflow", map[string]string{rel: "package tariff\n\nimport _ \"m/internal/domains/billing/tariff\"\n\ntype Params struct{}\n"}, false},
		{"второй домен — только в тесте пакета", map[string]string{rel: wf("billing/tariff"),
			"internal/workflows/billing/tariff/create_workflow_test.go": "package tariff\n\nimport _ \"m/internal/domains/identity/partner\"\n"}, true},
	}
	for _, c := range cases {
		c.files["go.mod"] = "module m\n"
		workflowDomainsCache = map[string][]string{}
		moduleCache = map[string]string{}
		methodSetsCache = map[string]map[string]map[string]bool{}
		got := false
		for _, m := range checkProject(t, c.files, rel) {
			got = got || strings.HasSuffix(m, "(workflow-single-domain)")
		}
		if got != c.want {
			t.Errorf("%s: ждали workflow-single-domain=%v", c.name, c.want)
		}
	}
}

func TestCrossContextImport(t *testing.T) {
	run := func(rel, imp string) []string {
		t.Helper()
		root := t.TempDir()
		files := map[string]string{"go.mod": "module example.com/svc\n\ngo 1.22\n", rel: "package x\n\nimport _ \"" + imp + "\"\n"}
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
	msgs := run("internal/entrypoints/admin/http/x/x.go", "example.com/svc/internal/entrypoints/system/http/healthcheck")
	if len(msgs) != 1 || !strings.Contains(msgs[0], "(layer-dependency-forbidden)") {
		t.Errorf("admin→system: ждали layer-dependency-forbidden, получили %v", msgs)
	}
	for _, c := range []struct{ rel, imp string }{
		{"internal/entrypoints/admin/http/x/x.go", "example.com/svc/internal/entrypoints/admin/http/middleware"},
		{"internal/entrypoints/admin/http/x/x.go", "example.com/svc/internal/workflows/billing/tariff"},
		{"internal/entrypoints/admin/http/x/x_test.go", "example.com/svc/internal/entrypoints/system/http/healthcheck"},
		{"internal/app/x.go", "example.com/svc/internal/entrypoints/system/http/healthcheck"},
	} {
		if msgs := run(c.rel, c.imp); len(msgs) != 0 {
			t.Errorf("%s → %s: ждали 0 находок, получили %v", c.rel, c.imp, msgs)
		}
	}
}
