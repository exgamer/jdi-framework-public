package common_test

import (
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
)

// commonImportPath Пакет самого Common — единственный разрешённый импорт не из стандартной библиотеки
const commonImportPath = "example.com/parking-service/internal/common"

// ioImports Стандартная библиотека с вводом-выводом и контекстом запроса: словарю не нужна
var ioImports = []string{"context", "database/sql", "net/http", "os"}

// TestCommon_ImportsOnlyStdlibAndCommon Код словаря импортирует только стандартную библиотеку без I/O и сам Common; тесты не проверяются
func TestCommon_ImportsOnlyStdlibAndCommon(t *testing.T) {
	violations, files, err := forbiddenImports(".")
	if err != nil {
		t.Fatal(err)
	}

	if files == 0 {
		t.Fatal("файлы Common не найдены — тест ничего не проверил")
	}

	if len(violations) > 0 {
		t.Fatalf("запрещённые импорты: %v", violations)
	}
}

// TestCommon_BoundaryCatchesForbiddenImport Проверка ловит I/O, внешний модуль и домен; образец — в testdata, вне кода Common
func TestCommon_BoundaryCatchesForbiddenImport(t *testing.T) {
	source, err := os.ReadFile(filepath.Join("testdata", "forbidden_imports.go.txt"))
	if err != nil {
		t.Fatal(err)
	}

	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "bad.go"), source, 0o600); err != nil {
		t.Fatal(err)
	}

	violations, _, err := forbiddenImports(dir)
	if err != nil {
		t.Fatal(err)
	}

	if len(violations) != 3 {
		t.Fatalf("want 3 violations, got %v", violations)
	}
}

func forbiddenImports(dir string) ([]string, int, error) {
	paths, err := filepath.Glob(filepath.Join(dir, "*.go"))
	if err != nil {
		return nil, 0, err
	}

	var violations []string

	files := 0

	for _, path := range paths {
		if strings.HasSuffix(path, "_test.go") {
			continue
		}

		file, err := parser.ParseFile(token.NewFileSet(), path, nil, parser.ImportsOnly)
		if err != nil {
			return nil, 0, err
		}

		files++

		for _, spec := range file.Imports {
			importPath, err := strconv.Unquote(spec.Path.Value)
			if err != nil {
				return nil, 0, err
			}

			if !isAllowedImport(importPath) {
				violations = append(violations, filepath.Base(path)+": "+importPath)
			}
		}
	}

	return violations, files, nil
}

// isAllowedImport Стандартная библиотека — первый элемент пути без точки
func isAllowedImport(importPath string) bool {
	if importPath == commonImportPath || strings.HasPrefix(importPath, commonImportPath+"/") {
		return true
	}

	first, _, _ := strings.Cut(importPath, "/")

	return !strings.Contains(first, ".") && !slices.Contains(ioImports, importPath)
}
