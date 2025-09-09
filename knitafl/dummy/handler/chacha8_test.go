package handler_test

import (
	. "main/handler"
	"slices"
	"testing"
)

func TestChaCha8Modified(t *testing.T) {
	p := make([]byte, 10000)
	n, err := PacketChacha8.Read(p)
	if err != nil {
		t.Fatalf("Read failed: %v", err)
	}
	prob0 := 0.2611         // 26.11%
	probPrintable := 0.3245 // 32.45%
	zeroCount := 0
	printableCount := 0
	for _, b := range p {
		if b == 0 {
			zeroCount++
			continue
		}
		if slices.Contains(PrintableChars, b) {
			printableCount++
		}
	}
	if float64(zeroCount)/float64(n) < prob0-0.05 || float64(zeroCount)/float64(n) > prob0+0.05 {
		t.Errorf("Expected approximately %.2f%% zeros, got %.2f%%", prob0*100, float64(zeroCount)/float64(n)*100)
	}
	if float64(printableCount)/float64(n) < probPrintable-0.05 || float64(printableCount)/float64(n) > probPrintable+0.05 {
		t.Errorf("Expected approximately %.2f%% printable characters, got %.2f%%", probPrintable*100, float64(printableCount)/float64(n)*100)
	}
}
