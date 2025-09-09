package knock_test

import (
	"log"
	"main/knock"
	"slices"
	"testing"
)

func TestQueryTCP4Port(t *testing.T) {
	p := knock.QueryTCP4PortList()
	log.Println(p)
	if slices.Contains(p, 22) {
		return
	}
	t.Errorf("port 22 not found in %v", p)
}

func TestQueryTCP6Port(t *testing.T) {
	p := knock.QueryTCP6PortList()
	log.Println(p)
	if slices.Contains(p, 22) {
		return
	}
	t.Errorf("port 22 not found in %v", p)
}

func TestQueryUDP4Port(t *testing.T) {
	p := knock.QueryUDP4PortList()
	log.Println(p)
}

func TestQueryUDP6Port(t *testing.T) {
	p := knock.QueryUDP6PortList()
	log.Println(p)
}
