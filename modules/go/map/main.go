// Command gomap — разбор Go-проекта для карты проекта (../map.py, слот map.build): пакеты, типы, методы,
// интерфейсы и встраивания, импорты внутри проекта, импорты роутеров. Только стандартная библиотека, без сети и
// без сборки проекта. Монорепозиторий: модуль пакета — ближайший go.mod вверх от пакета; импорт любого модуля
// проекта разрешается в каталог от корня проекта.
//
//	gomap <корень проекта>   stdout — JSON {"modules": [{"dir", "path"}], "packages": [...]}
package main

import (
	"encoding/json"
	"go/ast"
	"go/parser"
	"go/token"
	"go/types"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

type typeInfo struct {
	Name    string   `json:"name"`
	Kind    string   `json:"kind"`
	Line    int      `json:"line"`
	Doc     string   `json:"doc,omitempty"`
	Methods []string `json:"methods,omitempty"`
	Embeds  []embed  `json:"embeds,omitempty"`
	// Sigs — подпись метода без имён параметров («(context.Context, int64) (*Tariff, error)»)
	Sigs map[string]string `json:"sigs,omitempty"`
	// Fields — именованные поля структуры: имя, строка, имена из тегов json/db/form (кандидаты ПДн, tools/map/pd.py)
	Fields []fieldInfo `json:"fields,omitempty"`
}

type fieldInfo struct {
	Name    string   `json:"name"`
	Line    int      `json:"line"`
	Aliases []string `json:"aliases,omitempty"`
}

// tagNames — имена поля из тегов json, db, form (без опций и «-»)
func tagNames(lit *ast.BasicLit) []string {
	if lit == nil {
		return nil
	}
	raw, err := strconv.Unquote(lit.Value)
	if err != nil {
		return nil
	}
	var out []string
	for _, key := range []string{"json", "db", "form"} {
		name := strings.Split(reflect.StructTag(raw).Get(key), ",")[0]
		if name != "" && name != "-" {
			out = append(out, name)
		}
	}
	return out
}

// embed — встроенный тип: Dir — каталог пакета проекта (от корня), Ext — путь импорта вне проекта
type embed struct {
	Name string `json:"name"`
	Dir  string `json:"dir,omitempty"`
	Ext  string `json:"ext,omitempty"`
}

type fileInfo struct {
	File       string      `json:"file"`
	ParseError string      `json:"parse_error,omitempty"`
	Imports    []string    `json:"imports,omitempty"`
	Routers    []string    `json:"routers,omitempty"`
	Types      []*typeInfo `json:"types,omitempty"`
	Funcs      []string    `json:"funcs,omitempty"`
}

type pkgInfo struct {
	Dir    string      `json:"dir"`
	Module string      `json:"module,omitempty"`
	Name   string      `json:"name"`
	Doc    string      `json:"doc,omitempty"`
	Main   bool        `json:"main,omitempty"`
	Files  []*fileInfo `json:"files"`
}

var modLine = regexp.MustCompile(`(?m)^module\s+(\S+)`)

// routerPkgs — импорты роутеров HTTP: файл с таким импортом — кандидат в файл маршрутов
var routerPkgs = []string{"net/http", "github.com/gin-gonic/gin", "github.com/go-chi/chi", "github.com/labstack/echo",
	"github.com/gorilla/mux"}

type goModule struct{ dir, path string }

func skipDir(name string) bool {
	return name == "vendor" || name == "testdata" || name == "node_modules" || strings.HasPrefix(name, ".") ||
		strings.HasPrefix(name, "_")
}

// findModules — все go.mod проекта: каталог (от корня, «.» — корень) и путь модуля
func findModules(root string) []goModule {
	var out []goModule
	_ = filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			if path != root && skipDir(d.Name()) {
				return filepath.SkipDir
			}
			return nil
		}
		if d.Name() != "go.mod" {
			return nil
		}
		if b, err := os.ReadFile(path); err == nil {
			if m := modLine.FindSubmatch(b); m != nil {
				rel, _ := filepath.Rel(root, filepath.Dir(path))
				out = append(out, goModule{dir: filepath.ToSlash(rel), path: string(m[1])})
			}
		}
		return nil
	})
	// длинный путь модуля раньше: вложенный модуль побеждает родительский
	sort.Slice(out, func(i, j int) bool { return len(out[i].path) > len(out[j].path) })
	return out
}

func join(dir, rest string) string {
	if dir == "." || dir == "" {
		return rest
	}
	if rest == "" {
		return dir
	}
	return dir + "/" + rest
}

// resolve — импорт модуля проекта → каталог от корня проекта; вне проекта — ""
func resolve(mods []goModule, ip string) string {
	for _, m := range mods {
		if ip == m.path {
			return join(m.dir, "")
		}
		if strings.HasPrefix(ip, m.path+"/") {
			return join(m.dir, strings.TrimPrefix(ip, m.path+"/"))
		}
	}
	return ""
}

// moduleOf — ближайший go.mod вверх от каталога пакета
func moduleOf(mods []goModule, dir string) string {
	best, depth := "", -1
	for _, m := range mods {
		d := len(m.dir)
		if m.dir == "." {
			d = 0
		} else if dir != m.dir && !strings.HasPrefix(dir, m.dir+"/") {
			continue
		}
		if d > depth {
			best, depth = m.dir, d
		}
	}
	return best
}

func firstSentence(s string) string {
	s = strings.TrimSpace(strings.ReplaceAll(s, "\n", " "))
	if i := strings.Index(s, ". "); i > 0 {
		s = s[:i]
	}
	if r := []rune(s); len(r) > 120 {
		s = string(r[:120])
	}
	return s
}

func recvName(e ast.Expr) string {
	switch t := e.(type) {
	case *ast.StarExpr:
		return recvName(t.X)
	case *ast.IndexExpr:
		return recvName(t.X)
	case *ast.IndexListExpr:
		return recvName(t.X)
	case *ast.Ident:
		return t.Name
	}
	return ""
}

func exprName(e ast.Expr) string {
	switch t := e.(type) {
	case *ast.Ident:
		return t.Name
	case *ast.SelectorExpr:
		return exprName(t.X) + "." + t.Sel.Name
	case *ast.StarExpr:
		return exprName(t.X)
	}
	return ""
}

// embedOf — встроенный тип: без пакета — пакет файла, с пакетом проекта — его каталог, иначе — внешний
func embedOf(e ast.Expr, dir string, aliases map[string]string, mods []goModule) embed {
	switch t := e.(type) {
	case *ast.StarExpr:
		return embedOf(t.X, dir, aliases, mods)
	case *ast.IndexExpr:
		return embedOf(t.X, dir, aliases, mods)
	case *ast.IndexListExpr:
		return embedOf(t.X, dir, aliases, mods)
	case *ast.Ident:
		return embed{Name: t.Name, Dir: dir}
	case *ast.SelectorExpr:
		pkg := exprName(t.X)
		ip := aliases[pkg]
		if d := resolve(mods, ip); d != "" {
			return embed{Name: t.Sel.Name, Dir: d}
		}
		if ip == "" {
			ip = pkg
		}
		return embed{Name: t.Sel.Name, Ext: ip}
	}
	return embed{Name: types.ExprString(e), Ext: "?"}
}

func fieldTypes(fl *ast.FieldList) string {
	if fl == nil {
		return ""
	}
	var out []string
	for _, f := range fl.List {
		n := len(f.Names)
		if n == 0 {
			n = 1
		}
		for i := 0; i < n; i++ {
			out = append(out, types.ExprString(f.Type))
		}
	}
	return strings.Join(out, ", ")
}

func sig(ft *ast.FuncType) string {
	return "(" + fieldTypes(ft.Params) + ") (" + fieldTypes(ft.Results) + ")"
}

func addSig(t *typeInfo, name string, ft *ast.FuncType) {
	if t.Sigs == nil {
		t.Sigs = map[string]string{}
	}
	t.Sigs[name] = sig(ft)
}

func main() {
	root, _ := filepath.Abs(os.Args[1])
	mods := findModules(root)
	fset := token.NewFileSet()
	pkgs := map[string]*pkgInfo{}
	types := map[string]map[string]*typeInfo{} // каталог → тип → сведения (методы — из всех файлов пакета)
	_ = filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		name := d.Name()
		if d.IsDir() {
			if path != root && skipDir(name) {
				return filepath.SkipDir
			}
			return nil
		}
		if !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") || !d.Type().IsRegular() {
			return nil
		}
		rel, _ := filepath.Rel(root, path)
		dir := filepath.ToSlash(filepath.Dir(rel))
		f, err := parser.ParseFile(fset, path, nil, parser.ParseComments|parser.SkipObjectResolution)
		if err != nil {
			// не разобран — единица с ошибкой: модель читает файл сама, а не считает его отсутствующим
			pkgName := filepath.Base(filepath.Dir(path))
			if f != nil && f.Name != nil && f.Name.Name != "" && f.Name.Name != "_" {
				pkgName = f.Name.Name
			}
			p := pkgs[dir]
			if p == nil {
				p = &pkgInfo{Dir: dir, Name: pkgName, Module: moduleOf(mods, dir)}
				pkgs[dir] = p
				types[dir] = map[string]*typeInfo{}
			}
			msg := strings.ReplaceAll(strings.SplitN(err.Error(), "\n", 2)[0], path+":", "")
			p.Files = append(p.Files, &fileInfo{File: filepath.ToSlash(rel), ParseError: firstSentence(msg)})
			return nil
		}
		p := pkgs[dir]
		if p == nil {
			p = &pkgInfo{Dir: dir, Name: f.Name.Name, Module: moduleOf(mods, dir)}
			pkgs[dir] = p
			types[dir] = map[string]*typeInfo{}
		}
		if f.Doc != nil && p.Doc == "" {
			p.Doc = firstSentence(f.Doc.Text())
		}
		fi := &fileInfo{File: filepath.ToSlash(rel)}
		aliases := map[string]string{}
		for _, im := range f.Imports {
			ip := strings.Trim(im.Path.Value, `"`)
			alias := ip[strings.LastIndex(ip, "/")+1:]
			if im.Name != nil {
				alias = im.Name.Name
			}
			aliases[alias] = ip
			if d := resolve(mods, ip); d != "" {
				fi.Imports = append(fi.Imports, d)
			}
			for _, rp := range routerPkgs {
				if ip == rp || strings.HasPrefix(ip, rp+"/") {
					fi.Routers = append(fi.Routers, rp)
				}
			}
		}
		for _, decl := range f.Decls {
			switch g := decl.(type) {
			case *ast.GenDecl:
				if g.Tok != token.TYPE {
					continue
				}
				for _, s := range g.Specs {
					ts := s.(*ast.TypeSpec)
					t := types[dir][ts.Name.Name]
					if t == nil {
						t = &typeInfo{Name: ts.Name.Name}
						types[dir][ts.Name.Name] = t
					}
					t.Line = fset.Position(ts.Pos()).Line
					doc := ts.Doc
					if doc == nil {
						doc = g.Doc
					}
					if doc != nil {
						t.Doc = firstSentence(doc.Text())
					}
					switch tt := ts.Type.(type) {
					case *ast.InterfaceType:
						t.Kind = "interface"
						for _, m := range tt.Methods.List {
							if len(m.Names) == 0 {
								t.Embeds = append(t.Embeds, embedOf(m.Type, dir, aliases, mods))
							}
							for _, n := range m.Names {
								t.Methods = append(t.Methods, n.Name)
								if ft, ok := m.Type.(*ast.FuncType); ok {
									addSig(t, n.Name, ft)
								}
							}
						}
					case *ast.StructType:
						t.Kind = "struct"
						for _, fl := range tt.Fields.List {
							if len(fl.Names) == 0 {
								t.Embeds = append(t.Embeds, embedOf(fl.Type, dir, aliases, mods))
							}
							for _, n := range fl.Names {
								t.Fields = append(t.Fields, fieldInfo{Name: n.Name, Line: fset.Position(n.Pos()).Line, Aliases: tagNames(fl.Tag)})
							}
						}
					default:
						t.Kind = "type"
					}
					fi.Types = append(fi.Types, t)
				}
			case *ast.FuncDecl:
				if g.Recv != nil && len(g.Recv.List) > 0 {
					rn := recvName(g.Recv.List[0].Type)
					t := types[dir][rn]
					if t == nil {
						t = &typeInfo{Name: rn}
						types[dir][rn] = t
					}
					t.Methods = append(t.Methods, g.Name.Name)
					addSig(t, g.Name.Name, g.Type)
					continue
				}
				if g.Name.Name == "main" && f.Name.Name == "main" {
					p.Main = true
				}
				if ast.IsExported(g.Name.Name) {
					fi.Funcs = append(fi.Funcs, g.Name.Name)
				}
			}
		}
		p.Files = append(p.Files, fi)
		return nil
	})
	type modOut struct {
		Dir  string `json:"dir"`
		Path string `json:"path"`
	}
	out := struct {
		Modules  []modOut   `json:"modules"`
		Packages []*pkgInfo `json:"packages"`
	}{}
	for _, m := range mods {
		out.Modules = append(out.Modules, modOut{Dir: m.dir, Path: m.path})
	}
	sort.Slice(out.Modules, func(i, j int) bool { return out.Modules[i].Dir < out.Modules[j].Dir })
	for _, p := range pkgs {
		out.Packages = append(out.Packages, p)
	}
	sort.Slice(out.Packages, func(i, j int) bool { return out.Packages[i].Dir < out.Packages[j].Dir })
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(out)
}
