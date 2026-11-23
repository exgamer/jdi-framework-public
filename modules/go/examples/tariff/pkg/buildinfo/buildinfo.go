// Package buildinfo Версия и коммит сборки: в лог при старте и в healthcheck — при инциденте видно, что задеплоено
package buildinfo

import "runtime/debug"

// version Задаётся при сборке: -ldflags "-X example.com/parking-service/pkg/buildinfo.version=1.4.0"
var version = "dev"

// Info Версия сборки
type Info struct {
	Version string `json:"version"`
	// Commit vcs.revision, который go build пишет в бинарник из git; без git — пусто
	Commit string `json:"commit"`
}

func Read() Info {
	info := Info{Version: version}

	build, ok := debug.ReadBuildInfo()
	if !ok {
		return info
	}

	for _, setting := range build.Settings {
		if setting.Key == "vcs.revision" {
			info.Commit = setting.Value
		}
	}

	return info
}
