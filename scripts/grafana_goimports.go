// Import extractor for the Go half of the grafana/grafana module graph.
// Parses every .go file under the given roots with go/parser (ImportsOnly, a
// syntax-tree parse, all build configurations) and prints one TSV row per
// import: <file>\t<line>\t<import path>. Files without imports print line 0.
// Run from the lab root:
//   GOTOOLCHAIN=local GOFLAGS=-mod=mod go run scripts/grafana_goimports.go workdir/grafana pkg apps
package main

import (
	"fmt"
	"go/parser"
	"go/token"
	"io/fs"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

func main() {
	repo := os.Args[1]
	failed := 0
	for _, root := range os.Args[2:] {
		filepath.WalkDir(filepath.Join(repo, root), func(p string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() || !strings.HasSuffix(p, ".go") {
				return nil
			}
			rel, _ := filepath.Rel(repo, p)
			fset := token.NewFileSet()
			f, err := parser.ParseFile(fset, p, nil, parser.ImportsOnly)
			if err != nil {
				failed++
				fmt.Fprintf(os.Stderr, "parse-failed\t%s\n", rel)
				return nil
			}
			if len(f.Imports) == 0 {
				fmt.Printf("%s\t0\t\n", rel)
			}
			for _, im := range f.Imports {
				path, _ := strconv.Unquote(im.Path.Value)
				fmt.Printf("%s\t%d\t%s\n", rel, fset.Position(im.Pos()).Line, path)
			}
			return nil
		})
	}
	fmt.Fprintf(os.Stderr, "parse-failures\t%d\n", failed)
}
