package handler

import (
	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

func (h *Handler) UDP(udp *layers.UDP) {
	udp.SrcPort, udp.DstPort = udp.DstPort, udp.SrcPort

	h.fillPayload(1000)

	udp.SetNetworkLayerForChecksum(h.packet.NetworkLayer())
	udp.SerializeTo(h.buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
}
