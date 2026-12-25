// Caddy standard, recompilé avec une chaîne Go et des modules à jour (E02 partie 03 V02, A-M1).
// L'image finale ne contient pas de distribution : « caddy sonde <url> » remplace wget pour la sonde de santé.
package main

import (
	"fmt"
	"net/http"
	"os"
	"time"

	caddycmd "github.com/caddyserver/caddy/v2/cmd"

	_ "github.com/caddyserver/caddy/v2/modules/standard"
)

func main() {
	if len(os.Args) == 3 && os.Args[1] == "sonde" {
		os.Exit(sonder(os.Args[2]))
	}
	caddycmd.Main()
}

// sonder rend 0 seulement si l'URL répond 200, sans suivre de redirection.
func sonder(url string) int {
	client := http.Client{
		Timeout:       4 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	r, err := client.Get(url)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	defer r.Body.Close()
	if r.StatusCode != http.StatusOK {
		fmt.Fprintln(os.Stderr, "réponse", r.StatusCode)
		return 1
	}
	return 0
}
