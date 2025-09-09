package handler

import (
	"encoding/binary"
	"math/rand/v2"
	"time"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

var startTimeStampOption = rand.Uint32() / 2
var startTimeStamp = time.Now().UnixMilli()

var MssOption = layers.TCPOption{
	OptionType:   layers.TCPOptionKindMSS,
	OptionLength: 4,
	// 1460
	OptionData: []byte{0x05, 0xb4},
}

var SackOption = layers.TCPOption{
	OptionType:   layers.TCPOptionKindSACKPermitted,
	OptionLength: 2,
}

var NopOption = layers.TCPOption{
	OptionType: layers.TCPOptionKindNop,
}

var WscaleOption = layers.TCPOption{
	OptionType:   layers.TCPOptionKindWindowScale,
	OptionLength: 3,
	// 7
	OptionData: []byte{0x07},
}

func TimeStampOptionBuilder(timeStampEchoData []byte) layers.TCPOption {
	timeStampData := uint32(time.Now().UnixMilli()-startTimeStamp) + startTimeStampOption
	timeStampBytes := make([]byte, 8)
	binary.BigEndian.PutUint32(timeStampBytes, timeStampData)
	copy(timeStampBytes[4:], timeStampEchoData)
	return layers.TCPOption{
		OptionType:   layers.TCPOptionKindTimestamps,
		OptionLength: 10,
		OptionData:   timeStampBytes,
	}
}

var b2u32 = map[bool]uint32{
	true:  1,
	false: 0,
}

func calculateTCPWindow(tcp *layers.TCP) uint16 {
	r := rand.IntN(100)
	baseWindow := tcp.Window
	if baseWindow == 0 {
		baseWindow = 65535
	}

	switch {
	case r < 2:
		return 0
	case r < 8:
		maxVal := min(int(baseWindow), 128)
		return uint16(rand.IntN(maxVal) + 1)
	case r < 15:
		maxVal := min(int(baseWindow), 1024)
		return uint16(rand.IntN(maxVal) + 128)
	case r < 30:
		maxVal := min(int(baseWindow), 8192)
		return uint16(rand.IntN(maxVal) + 1024)
	case r < 50:
		return baseWindow
	case r < 65:
		return baseWindow / 2
	case r < 80:
		doubled := uint32(baseWindow) * 2
		if doubled > 65535 {
			return 65535
		}
		return uint16(doubled)
	case r < 90:
		return max(baseWindow>>7, 1)
	default:
		return baseWindow >> uint16(rand.IntN(7)+1)
	}
}

func shouldSendWindowUpdate(tcp *layers.TCP) bool {
	return !tcp.SYN && !tcp.FIN && rand.IntN(100) < 5
}

func createWindowUpdate(tcp *layers.TCP) *layers.TCP {
	return &layers.TCP{
		SrcPort: tcp.DstPort,
		DstPort: tcp.SrcPort,
		Seq:     tcp.Ack,
		Ack:     tcp.Seq + uint32(len(tcp.Payload)) + b2u32[tcp.SYN] + b2u32[tcp.FIN],
		ACK:     true,
		Window:  65535,
		Urgent:  0,
		Options: []layers.TCPOption{},
	}
}

func NewAckTcpResponse(tcp *layers.TCP) *layers.TCP {
	seq := tcp.Ack
	// For SYN packets, tcp.Ack is 0, so we need a proper initial sequence number
	if tcp.SYN && !tcp.ACK {
		seq = rand.Uint32()
	}
	urgentPtr := uint16(0)
	if rand.IntN(100) < 5 && len(tcp.Payload) > 0 {
		urgentPtr = uint16(rand.IntN(min(len(tcp.Payload), 1000)) + 1)
	}

	return &layers.TCP{
		SrcPort: tcp.DstPort,
		DstPort: tcp.SrcPort,
		Seq:     seq,
		Ack:     tcp.Seq + uint32(len(tcp.Payload)) + b2u32[tcp.SYN] + b2u32[tcp.FIN],
		ACK:     true,
		URG:     urgentPtr > 0,
		Window:  calculateTCPWindow(tcp),
		Urgent:  urgentPtr,
		Options: []layers.TCPOption{},
	}
}

func (h *Handler) TCP(tcp *layers.TCP) {
	if shouldSendWindowUpdate(tcp) {
		windowUpdateTcp := createWindowUpdate(tcp)
		windowUpdateTcp.SetNetworkLayerForChecksum(h.packet.NetworkLayer())
		windowUpdateTcp.SerializeTo(h.buf, gopacket.SerializeOptions{
			FixLengths:       true,
			ComputeChecksums: true,
		})
		h.SwitchBuf()
	}

	newTcp := NewAckTcpResponse(tcp)
	if tcp.SYN && !tcp.ACK {
		newTcp.SYN = true
		newTcp.Options = append(newTcp.Options, MssOption)
		newTcp.Options = append(newTcp.Options, SackOption)
		for _, opt := range tcp.Options {
			if opt.OptionType == layers.TCPOptionKindTimestamps {
				newTcp.Options = append(newTcp.Options, TimeStampOptionBuilder(opt.OptionData[0:4]))
			}
		}
		newTcp.Options = append(newTcp.Options, NopOption)
		newTcp.Options = append(newTcp.Options, WscaleOption)
	} else {
		newTcp.Options = append(newTcp.Options, NopOption)
		newTcp.Options = append(newTcp.Options, NopOption)
		for _, opt := range tcp.Options {
			if opt.OptionType == layers.TCPOptionKindTimestamps {
				newTcp.Options = append(newTcp.Options, TimeStampOptionBuilder(opt.OptionData[0:4]))
			}
		}
	}
	if !tcp.SYN {
		r := rand.IntN(10)
		if r < 1 || tcp.FIN {
			newTcp.FIN = true
		} else if r < 3 {
			newTcp.PSH = true
		}

		if newTcp.PSH || (rand.IntN(10) < 6 && !newTcp.FIN) {
			h.fillPayload(newTcp.Window)
		}
	}

	newTcp.SetNetworkLayerForChecksum(h.packet.NetworkLayer())
	newTcp.SerializeTo(h.buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
}

func (h *Handler) fillPayload(windowSize uint16) {
	var payloadSize int
	r := rand.IntN(100)

	switch {
	case r < 80:
		// Respect window size
		if windowSize == 0 {
			payloadSize = rand.IntN(1000) + 1
		} else {
			payloadSize = rand.IntN(int(windowSize)) + 1
		}
	case r < 95:
		// Send exactly window size
		if windowSize == 0 {
			payloadSize = rand.IntN(1000) + 1
		} else {
			payloadSize = int(windowSize)
		}
	default:
		// Exceed window size (out-of-window testing)
		payloadSize = int(windowSize) + rand.IntN(1000) + 1
	}

	if payloadSize > 65535 {
		payloadSize = 65535
	}

	payload := make([]byte, payloadSize)
	PacketChacha8.Read(payload)
	payloadLayer := gopacket.Payload(payload)
	payloadLayer.SerializeTo(h.buf, gopacket.SerializeOptions{
		FixLengths:       true,
		ComputeChecksums: true,
	})
}
