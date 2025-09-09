package handler

import (
	"log"
	"main/dlayers"
	"os"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

func (h *Handler) RoCEv2(udp *layers.UDP) {
	rocev2Layer := h.packet.Layer(dlayers.LayerTypeRoCEv2)
	if rocev2Layer == nil {
		h.UDP(udp)
		return
	}
	udp.SrcPort, udp.DstPort = udp.DstPort, udp.SrcPort
	rocev2 := rocev2Layer.(*dlayers.RoCEv2)

	// TODO: Need handshake through TCP
	_, err := os.Stat("workspace/rocev2detected")
	if err != nil && os.IsNotExist(err) {
		if _, err := os.OpenFile("workspace/rocev2detected", os.O_CREATE|os.O_WRONLY, 0644); err != nil {
			log.Panicln("Failed to create rocev2detected file:", err)
		}
	}

	rocev2.SetNetworkLayerForICRC(h.packet.NetworkLayer())
	rocev2.SetUDPLayerForICRC(udp)
	rocev2.SerializeTo(h.buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
	udp.SetNetworkLayerForChecksum(h.packet.NetworkLayer())
	udp.SerializeTo(h.buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
}
