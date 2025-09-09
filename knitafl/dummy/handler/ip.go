package handler

import (
	"io"
	"log"

	"math/rand/v2"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

type Handler struct {
	w      io.Writer
	packet gopacket.Packet
	bufs   []gopacket.SerializeBuffer
	buf    gopacket.SerializeBuffer
}

func New(w io.Writer, packet gopacket.Packet) *Handler {
	handler := &Handler{
		w:      w,
		packet: packet,
		bufs:   make([]gopacket.SerializeBuffer, 0),
	}
	handler.SwitchBuf()
	return handler
}

func (h *Handler) SwitchBuf() {
	h.bufs = append(h.bufs, gopacket.NewSerializeBuffer())
	h.buf = h.bufs[len(h.bufs)-1]
}

func (h *Handler) Send() {
	for _, buf := range h.bufs {
		if _, err := h.w.Write(buf.Bytes()); err != nil {
			log.Panicln(err)
		}
	}
}

func (h *Handler) IPV4() error {
	newIpv4 := &layers.IPv4{
		Version: 4,
	}
	if ipv4Layer := h.packet.Layer(layers.LayerTypeIPv4); ipv4Layer != nil {
		// Set IPV4 layer first for TCP layer to calculate checksum
		ipv4 := ipv4Layer.(*layers.IPv4)
		newIpv4.IHL = ipv4.IHL
		newIpv4.TOS = ipv4.TOS
		newIpv4.Id = uint16(rand.Uint32())
		newIpv4.Flags = ipv4.Flags
		newIpv4.FragOffset = ipv4.FragOffset
		newIpv4.TTL = uint8(rand.UintN(32) + 32)
		newIpv4.Protocol = ipv4.Protocol
		newIpv4.SrcIP, newIpv4.DstIP = ipv4.DstIP, ipv4.SrcIP
		// We don't need to copy Options and Padding as we are not modifying them
		newIpv4.Options = ipv4.Options
		newIpv4.Padding = ipv4.Padding
	}
	if tcpLayer := h.packet.Layer(layers.LayerTypeTCP); tcpLayer != nil {
		if tcp := tcpLayer.(*layers.TCP); tcp.RST {
			return nil
		}
		h.TCP(tcpLayer.(*layers.TCP))
	}
	if udpLayer := h.packet.Layer(layers.LayerTypeUDP); udpLayer != nil {
		h.UDP(udpLayer.(*layers.UDP))
	}
	if ipv4Layer := h.packet.Layer(layers.LayerTypeIPv4); ipv4Layer != nil {
		for _, buf := range h.bufs {
			if err := newIpv4.SerializeTo(buf, gopacket.SerializeOptions{
				FixLengths:       true,
				ComputeChecksums: true,
			}); err != nil {
				log.Panicln(err)
			}
		}
	}
	h.Send()
	return nil
}

func (h *Handler) IPV6() error {
	newIpv6 := &layers.IPv6{
		Version: 6,
	}
	if ipv6Layer := h.packet.Layer(layers.LayerTypeIPv6); ipv6Layer != nil {
		// Set IPV6 layer first for TCP layer to calculate checksum
		ipv6 := ipv6Layer.(*layers.IPv6)
		newIpv6.TrafficClass = ipv6.TrafficClass
		newIpv6.FlowLabel = ipv6.FlowLabel
		newIpv6.NextHeader = ipv6.NextHeader
		newIpv6.HopLimit = uint8(rand.UintN(32) + 32)
		newIpv6.SrcIP, newIpv6.DstIP = ipv6.DstIP, ipv6.SrcIP
		// We don't need to copy HopByHop as we are not modifying it
		newIpv6.HopByHop = ipv6.HopByHop
	}
	if tcpLayer := h.packet.Layer(layers.LayerTypeTCP); tcpLayer != nil {
		if tcp := tcpLayer.(*layers.TCP); tcp.RST {
			return nil
		}
		h.TCP(tcpLayer.(*layers.TCP))
	}
	if udpLayer := h.packet.Layer(layers.LayerTypeUDP); udpLayer != nil {
		h.UDP(udpLayer.(*layers.UDP))
	}
	if ipv6Layer := h.packet.Layer(layers.LayerTypeIPv6); ipv6Layer != nil {
		for _, buf := range h.bufs {
			if err := newIpv6.SerializeTo(buf, gopacket.SerializeOptions{
				FixLengths:       true,
				ComputeChecksums: true,
			}); err != nil {
				log.Panicln(err)
			}
		}
	}
	h.Send()
	return nil
}
