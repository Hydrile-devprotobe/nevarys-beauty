package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

// La sonde de santé remplace wget : elle ne réussit que sur une réponse 200.
func TestSonde(t *testing.T) {
	for code, attendu := range map[int]int{200: 0, 204: 1, 302: 1, 403: 1, 500: 1} {
		s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Location", "/ailleurs")
			w.WriteHeader(code)
		}))
		if obtenu := sonder(s.URL); obtenu != attendu {
			t.Errorf("réponse %d : code %d, attendu %d", code, obtenu, attendu)
		}
		s.Close()
	}
	if sonder("http://127.0.0.1:1/") != 1 {
		t.Error("serveur absent : la sonde doit échouer")
	}
}
