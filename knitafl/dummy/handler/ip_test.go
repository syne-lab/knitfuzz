package handler_test

import (
	"bytes"
	"encoding/hex"
	"log"
	"main/handler"
	"strings"
	"testing"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

func PrintBuf(buf bytes.Buffer) {
	s := hex.EncodeToString(buf.Bytes())
	ss := strings.Split(s, "")
	var sbuilder strings.Builder
	sbuilder.WriteString("\n")
	for i := 0; i < len(ss); i += 2 {
		sbuilder.WriteString("0x")
		sbuilder.WriteString(ss[i])
		sbuilder.WriteString(ss[i+1])
		if i%32 == 30 {
			sbuilder.WriteString(",\n")
		} else {
			sbuilder.WriteString(", ")
		}
	}
	log.Println(sbuilder.String())
}

var ipv4Packet = []byte{
	0x45, 0x00, 0x00, 0x3c, 0x73, 0x79, 0x40, 0x00, 0x40, 0x06, 0xc1, 0xe7, 0x80, 0xe6, 0x00, 0x00,
	0x8e, 0xfb, 0x20, 0x6e,
}

func TestIPV4(t *testing.T) {
	var buf bytes.Buffer
	p := gopacket.NewPacket(ipv4Packet, layers.LayerTypeIPv4, gopacket.Default)
	h := handler.New(&buf, p)
	h.IPV4()
	checking := buf.Bytes()
	p = gopacket.NewPacket(checking, layers.LayerTypeIPv4, gopacket.Default)
	err, r := p.NetworkLayer().(*layers.IPv4).VerifyChecksum()
	if err != nil || !r.Valid {
		t.Fatal("IPV4 checksum failed")
	}
	// Identification
	checking[4] = 0x00
	checking[5] = 0x00
	// TTL
	checking[8] = 0x00
	// Checksum
	checking[10] = 0x00
	checking[11] = 0x00
	if !bytes.Equal(checking, []byte{
		0x45, 0x00, 0x00, 0x3c, 0x00, 0x00, 0x40, 0x00, 0x00, 0x06, 0x00, 0x00, 0x8e, 0xfb, 0x20, 0x6e,
		0x80, 0xe6, 0x00, 0x00,
	}) {
		t.Fatal("IPV4 failed")
	}
}
