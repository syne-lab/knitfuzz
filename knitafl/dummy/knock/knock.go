package knock

import (
	"bufio"
	"log"
	"main/device"
	"main/handler"
	"math/rand"
	"net"
	"os"
	"os/signal"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

type Knock struct {
	ifce    *device.Interface
	tcpIPv4 layers.IPv4
	tcpIPv6 layers.IPv6
	udpIPv4 layers.IPv4
	udpIPv6 layers.IPv6
}

func New(ifce *device.Interface) *Knock {
	return &Knock{
		ifce: ifce,
		tcpIPv4: layers.IPv4{
			Version:    4,
			TOS:        0,
			Id:         uint16(rand.Uint32()),
			Flags:      layers.IPv4DontFragment,
			FragOffset: 0,
			TTL:        64,
			Protocol:   layers.IPProtocolTCP,
			SrcIP:      net.ParseIP("10.191.98.10"),
			DstIP:      ifce.Ipv4,
		},
		tcpIPv6: layers.IPv6{
			Version:      6,
			TrafficClass: 0,
			FlowLabel:    0,
			NextHeader:   layers.IPProtocolTCP,
			HopLimit:     64,
			SrcIP:        net.ParseIP("2001:db8::191"),
			DstIP:        ifce.Ipv6,
			HopByHop:     nil,
		},
		udpIPv4: layers.IPv4{
			Version:    4,
			TOS:        0,
			Id:         uint16(rand.Uint32()),
			Flags:      layers.IPv4DontFragment,
			FragOffset: 0,
			TTL:        64,
			Protocol:   layers.IPProtocolUDP,
			SrcIP:      net.ParseIP("10.191.98.10"),
			DstIP:      ifce.Ipv4,
		},
		udpIPv6: layers.IPv6{
			Version:      6,
			TrafficClass: 0,
			FlowLabel:    0,
			NextHeader:   layers.IPProtocolUDP,
			HopLimit:     64,
			SrcIP:        net.ParseIP("2001:db8::191"),
			DstIP:        ifce.Ipv6,
			HopByHop:     nil,
		},
	}
}

func QueryTCP4PortList() []int {
	return queryPortList("/proc/net/tcp")
}

func QueryTCP6PortList() []int {
	return queryPortList("/proc/net/tcp6")
}

func QueryUDP4PortList() []int {
	return queryPortList("/proc/net/udp")
}

func QueryUDP6PortList() []int {
	return queryPortList("/proc/net/udp6")
}

func queryPortList(procNetPath string) []int {
	var portListMap = make(map[int]bool)
	procNet, err := os.Open(procNetPath)
	if err != nil {
		log.Fatalf("open %s error: %v", procNetPath, err)
	}
	defer procNet.Close()
	r := bufio.NewReader(procNet)

	for {
		line, isPrefix, err := r.ReadLine()
		if err != nil {
			if err.Error() == "EOF" {
				break
			}
			log.Fatalf("read error: %v", err)
		}
		if isPrefix {
			log.Fatalf("isPrefix is true")
		}
		fields := strings.Fields(string(line))

		if len(fields) < 4 {
			continue
		}

		if strings.Contains(procNetPath, "tcp") && fields[3] != "0A" {
			continue
		}

		local := fields[1]
		localFields := strings.Split(local, ":")
		if len(localFields) < 2 {
			continue
		}
		port, err := strconv.ParseInt(localFields[1], 16, 0)
		if err != nil {
			continue
		}
		portListMap[int(port)] = true
	}
	var portList []int
	for port := range portListMap {
		portList = append(portList, port)
	}
	return portList
}

func (*Knock) buildKnockTCP() layers.TCP {
	tcp := layers.TCP{
		SrcPort: layers.TCPPort(rand.Uint32()),
		DstPort: 0,
		Seq:     rand.Uint32(),
		Ack:     0,
		SYN:     true,
		Window:  256,
		Urgent:  0,
		Options: []layers.TCPOption{},
	}
	tcp.Options = append(tcp.Options, handler.MssOption)
	tcp.Options = append(tcp.Options, handler.SackOption)
	tcp.Options = append(tcp.Options, handler.TimeStampOptionBuilder([]byte{0, 0, 0, 0}))
	tcp.Options = append(tcp.Options, handler.NopOption)
	tcp.Options = append(tcp.Options, handler.WscaleOption)
	return tcp
}

func (k *Knock) buildKnockTCP4(port int) []byte {
	ipv4Tcp := k.buildKnockTCP()
	ipv4Tcp.SetNetworkLayerForChecksum(&k.tcpIPv4)
	buf := gopacket.NewSerializeBuffer()
	ipv4Tcp.DstPort = layers.TCPPort(port)
	ipv4Tcp.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	k.tcpIPv4.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	return buf.Bytes()
}

func (k *Knock) buildKnockTCP6(port int) []byte {
	ipv6Tcp := k.buildKnockTCP()
	ipv6Tcp.SetNetworkLayerForChecksum(&k.tcpIPv6)
	buf := gopacket.NewSerializeBuffer()
	ipv6Tcp.DstPort = layers.TCPPort(port)
	ipv6Tcp.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	k.tcpIPv6.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	return buf.Bytes()
}

func (*Knock) buildKnockUDP() layers.UDP {
	udp := layers.UDP{
		SrcPort: layers.UDPPort(rand.Uint32()),
		DstPort: 0,
	}
	return udp
}

func (k *Knock) buildKnockUDP4(port int) []byte {
	ipv4Udp := k.buildKnockUDP()
	ipv4Udp.SetNetworkLayerForChecksum(&k.udpIPv4)
	buf := gopacket.NewSerializeBuffer()
	ipv4Udp.DstPort = layers.UDPPort(port)
	ipv4Udp.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	k.udpIPv4.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	return buf.Bytes()
}

func (k *Knock) buildKnockUDP6(port int) []byte {
	ipv6Udp := k.buildKnockUDP()
	ipv6Udp.SetNetworkLayerForChecksum(&k.udpIPv6)
	buf := gopacket.NewSerializeBuffer()
	ipv6Udp.DstPort = layers.UDPPort(port)
	ipv6Udp.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	k.udpIPv6.SerializeTo(buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	return buf.Bytes()
}

func (k *Knock) Run() {
	// Create Unix Domain Socket
	syscall.Unlink("/tmp/dummy.sock")
	ln, err := net.ListenUnix("unix", &net.UnixAddr{Name: "/tmp/dummy.sock", Net: "unix"})
	if err != nil {
		log.Fatalf("listen error: %v", err)
	}
	defer ln.Close()
	sigc := make(chan os.Signal, 1)
	signal.Notify(sigc, os.Interrupt, syscall.SIGTERM)
	go func(c chan os.Signal) {
		<-c
		ln.Close()
		os.Exit(0)
	}(sigc)
	for {
		c, err := ln.Accept()
		if err != nil {
			continue
		}
		// Za Warudo
		runtime.GC()
		go func(conn net.Conn) {
			defer conn.Close()
			buf := make([]byte, 32)
			stopChan := make(chan bool)
			for {
				n, err := conn.Read(buf)
				if err != nil {
					break
				}
				if n == 0 {
					break
				}
				go k.knockTCPV4(stopChan)
				go k.knockTCPV6(stopChan)
				go k.knockUDPV4(stopChan)
				go k.knockUDPV6(stopChan)
			}
			stopChan <- true
		}(c)
	}
}

func (k *Knock) knockUDPV6(stopChan chan bool) {
	for range 3 {
		udp6Ports := QueryUDP6PortList()
		for _, port := range udp6Ports {
			v := k.buildKnockUDP6(port)
			k.Send(v)
		}
		timer := time.NewTimer(20 * time.Millisecond)
		select {
		case <-stopChan:
			timer.Stop()
			return
		case <-timer.C:
		}
	}
}

func (k *Knock) knockUDPV4(stopChan chan bool) {
	for range 3 {
		udp4Ports := QueryUDP4PortList()
		for _, port := range udp4Ports {
			v := k.buildKnockUDP4(port)
			k.Send(v)
		}
		timer := time.NewTimer(20 * time.Millisecond)
		select {
		case <-stopChan:
			timer.Stop()
			return
		case <-timer.C:
		}
	}
}

func (k *Knock) knockTCPV6(stopChan chan bool) {
	for range 3 {
		tcp6Ports := QueryTCP6PortList()
		for _, port := range tcp6Ports {
			v := k.buildKnockTCP6(port)
			k.Send(v)
		}
		timer := time.NewTimer(20 * time.Millisecond)
		select {
		case <-stopChan:
			timer.Stop()
			return
		case <-timer.C:
		}
	}
}

func (k *Knock) knockTCPV4(stopChan chan bool) {
	for range 3 {
		tcp4Ports := QueryTCP4PortList()
		for _, port := range tcp4Ports {
			v := k.buildKnockTCP4(port)
			k.Send(v)
		}
		timer := time.NewTimer(20 * time.Millisecond)
		select {
		case <-stopChan:
			timer.Stop()
			return
		case <-timer.C:
		}
	}
}

func (k *Knock) Send(buf []byte) {
	k.ifce.Write(buf)
}
