package main

import (
	"log"
	"main/device"
	"main/handler"
	"main/knock"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
	"github.com/vishvananda/netns"
	"golang.org/x/sync/errgroup"
)

func main() {
	netns.DeleteNamed("fuzz")
	nsHandle, err := netns.NewNamed("fuzz")
	if err != nil {
		log.Fatal(err)
	}
	defer nsHandle.Close()
	defer netns.DeleteNamed("fuzz")
	if err != nil {
		log.Fatal(err)
	}
	ifce, err := device.NewTun("tun0")
	if err != nil {
		log.Fatal(err)
	}
	defer ifce.Close()
	k := knock.New(ifce)
	go k.Run()
	packet := make([]byte, 65536)
	g := new(errgroup.Group)
	// Limit the number of goroutines to prevent memory exhaustion
	g.SetLimit(10000)
	for {
		n, err := ifce.Read(packet)
		if err != nil {
			log.Fatal(err)
		}
		ipVersion := packet[0] >> 4
		switch ipVersion {
		case 4:
			p := gopacket.NewPacket(packet[:n], layers.LayerTypeIPv4, gopacket.Default)
			h := handler.New(ifce, p)
			g.TryGo(h.IPV4)
		case 6:
			p := gopacket.NewPacket(packet[:n], layers.LayerTypeIPv6, gopacket.Default)
			h := handler.New(ifce, p)
			g.TryGo(h.IPV6)
		}
	}
}
