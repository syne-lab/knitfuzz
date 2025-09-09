package dlayers

import (
	"encoding/binary"
	"fmt"
	"hash/crc32"

	"github.com/gopacket/gopacket"
	"github.com/gopacket/gopacket/layers"
)

var LayerTypeRoCEv2 = gopacket.RegisterLayerType(1001, gopacket.LayerTypeMetadata{
	Name:    "RoCEv2",
	Decoder: gopacket.DecodeFunc(decodeRoCEv2Layer),
})

type icrcChecksum struct {
	pseudoIPHeader  []byte
	pseudoUDPHeader []byte
}

type RDETH struct {
	// Reserve (8 bits)
	Reserve uint8
	// End-to-End Context (24 bits)
	E2ECtx uint32
}

type DETH struct {
	// Queue Key (32 bits)
	QKey uint32
	// Reserve (8 bits)
	Reserve uint8
	// Source QP (24 bits)
	SrcQP uint32
}

type RETH struct {
	// Virtual Address (64 bits)
	VA uint64
	// RKey (32 bits)
	RKey uint32
	// DMA Length (32 bits)
	DMAlen uint32
}

type AtomicETH struct {
	// Virtual Address (64 bits)
	VA uint64
	// RKey (32 bits)
	RKey uint32
	// Swap (or Add) Data (64 bits)
	SwapDt uint64
	// Compare Data (64 bits)
	CmpDt uint64
}

type AETH struct {
	// Syndrome (8 bits)
	Syndrome uint8
	// Message Sequence Number (24 bits)
	MSN uint32
}

type AtomicAckETH struct {
	// Original Remote Data (64 bits)
	OrigRemDt uint64
}

type ImmDt struct {
	// Immediate Data (4 bytes)
	Data uint32
}

type IETH struct {
	// R_Key (32 bits)
	RKey uint32
}

type RoCEv2 struct {
	layers.BaseLayer

	// Operation Code (8 bits)
	OpCode uint8
	// Solicited Event (1 bit)
	SE bool
	// MigReq (1 bit)
	M bool
	// Pad Count (2 bits)
	Pad uint8
	// Transport Header Version (4 bits)
	TVer uint8
	// Partition Key (16 bits)
	PKey uint16
	// Reserve 8 (8 bits)
	Resv8 uint8
	// Destination QP (24 bits)
	DestQP uint32
	// AckReq (1 bit)
	AckReq bool
	// Reserve 7 (7 bits)
	Resv7 uint8
	// Packet Sequence Number (24 bits)
	PSN uint32

	RDETH        *RDETH
	DETH         *DETH
	RETH         *RETH
	AtomicETH    *AtomicETH
	AETH         *AETH
	AtomicAckETH *AtomicAckETH
	ImmDt        *ImmDt
	IETH         *IETH
	icrcChecksum
	ICRC uint32
}

func (r *RoCEv2) LayerType() gopacket.LayerType {
	return LayerTypeRoCEv2
}

func (r *RoCEv2) NextLayerType() gopacket.LayerType {
	return gopacket.LayerTypePayload
}

func (r *RoCEv2) CanDecode() gopacket.LayerClass {
	return LayerTypeRoCEv2
}

func (r *RoCEv2) DecodeFromBytes(data []byte, df gopacket.DecodeFeedback) error {
	length := len(data)
	if length < 12 {
		df.SetTruncated()
		return fmt.Errorf("invalid BTH header. Length %d is less than 12 bytes", len(data))
	}
	r.OpCode = data[0]
	opCode75 := (r.OpCode & 0xe0) >> 5
	opCode40 := r.OpCode & 0x1f
	switch opCode75 {
	case 0b000:
		switch opCode40 {
		case 0b00011:
			fallthrough
		case 0b00101:
			fallthrough
		case 0b01001:
			r.ImmDt = &ImmDt{}
		case 0b00110:
			fallthrough
		case 0b01010:
			fallthrough
		case 0b01100:
			r.RETH = &RETH{}
		case 0b01011:
			r.RETH = &RETH{}
			r.ImmDt = &ImmDt{}
		case 0b01101:
			fallthrough
		case 0b10000:
			fallthrough
		case 0b10001:
			r.AETH = &AETH{}
		case 0b10011:
			fallthrough
		case 0b10100:
			r.AtomicETH = &AtomicETH{}
		case 0b10010:
			r.AETH = &AETH{}
			r.AtomicAckETH = &AtomicAckETH{}
		case 0b10110:
			fallthrough
		case 0b10111:
			r.IETH = &IETH{}
		}
	case 0b001:
		switch opCode40 {
		case 0b00110:
			fallthrough
		case 0b01010:
			r.RETH = &RETH{}
		case 0b00011:
			fallthrough
		case 0b00101:
			fallthrough
		case 0b01001:
			r.ImmDt = &ImmDt{}
		case 0b01011:
			r.RETH = &RETH{}
			r.ImmDt = &ImmDt{}
		}
	case 0b010:
		r.RDETH = &RDETH{}
		switch opCode40 {
		case 0b00000:
			fallthrough
		case 0b00001:
			fallthrough
		case 0b00010:
			fallthrough
		case 0b00100:
			fallthrough
		case 0b00111:
			fallthrough
		case 0b01000:
			fallthrough
		case 0b10101:
			r.DETH = &DETH{}
		case 0b00011:
			fallthrough
		case 0b00101:
			fallthrough
		case 0b01001:
			r.DETH = &DETH{}
			r.ImmDt = &ImmDt{}
		case 0b00110:
			fallthrough
		case 0b01010:
			fallthrough
		case 0b01100:
			r.DETH = &DETH{}
			r.RETH = &RETH{}
		case 0b01011:
			r.DETH = &DETH{}
			r.RETH = &RETH{}
			r.ImmDt = &ImmDt{}
		case 0b01101:
			fallthrough
		case 0b01111:
			fallthrough
		case 0b10000:
			fallthrough
		case 0b10001:
			r.AETH = &AETH{}
		case 0b10010:
			r.AETH = &AETH{}
			r.AtomicAckETH = &AtomicAckETH{}
		case 0b10011:
			fallthrough
		case 0b10100:
			r.DETH = &DETH{}
			r.AtomicETH = &AtomicETH{}
		}
	case 0b011:
		r.DETH = &DETH{}
		if opCode40 == 0b00101 {
			r.ImmDt = &ImmDt{}
		}
	}
	r.SE = (data[1] & 0x80) != 0
	r.M = (data[1] & 0x40) != 0
	r.Pad = (data[1] & 0x30) >> 4
	r.TVer = (data[1] & 0x0f)
	r.PKey = (uint16(data[2]) << 8) | uint16(data[3])
	r.Resv8 = data[4]
	r.DestQP = (uint32(data[5]) << 16) |
		(uint32(data[6]) << 8) | uint32(data[7])
	r.AckReq = (data[8] & 0x80) != 0
	r.Resv7 = (data[8] & 0x7f)
	r.PSN = (uint32(data[9]) << 16) |
		(uint32(data[10]) << 8) | uint32(data[11])
	headerPos := 12
	if r.RDETH != nil {
		if length < headerPos+4 {
			df.SetTruncated()
			return fmt.Errorf("invalid RDETH header. Length %d is less than %d bytes", length, headerPos+4)
		}
		r.RDETH.Reserve = data[headerPos]
		headerPos++
		r.RDETH.E2ECtx = (uint32(data[headerPos]) << 16) |
			(uint32(data[headerPos+1]) << 8) | uint32(data[headerPos+2])
		headerPos += 3
	}
	if r.DETH != nil {
		if length < headerPos+8 {
			df.SetTruncated()
			return fmt.Errorf("invalid DETH header. Length %d is less than %d bytes", length, headerPos+8)
		}
		r.DETH.QKey = binary.BigEndian.Uint32(data[headerPos : headerPos+4])
		r.DETH.Reserve = data[headerPos+4]
		r.DETH.SrcQP = (uint32(data[headerPos+5]) << 16) |
			(uint32(data[headerPos+6]) << 8) | uint32(data[headerPos+7])
		headerPos += 8
	}
	if r.RETH != nil {
		if length < headerPos+16 {
			df.SetTruncated()
			return fmt.Errorf("invalid RETH header. Length %d is less than %d bytes", length, headerPos+16)
		}
		r.RETH.VA = binary.BigEndian.Uint64(data[headerPos : headerPos+8])
		r.RETH.RKey = binary.BigEndian.Uint32(data[headerPos+8 : headerPos+12])
		r.RETH.DMAlen = binary.BigEndian.Uint32(data[headerPos+12 : headerPos+16])
		headerPos += 16
	}
	if r.AtomicETH != nil {
		if length < headerPos+28 {
			df.SetTruncated()
			return fmt.Errorf("invalid AtomicETH header. Length %d is less than %d bytes", length, headerPos+28)
		}
		r.AtomicETH.VA = binary.BigEndian.Uint64(data[headerPos : headerPos+8])
		r.AtomicETH.RKey = binary.BigEndian.Uint32(data[headerPos+8 : headerPos+12])
		r.AtomicETH.SwapDt = binary.BigEndian.Uint64(data[headerPos+12 : headerPos+20])
		r.AtomicETH.CmpDt = binary.BigEndian.Uint64(data[headerPos+20 : headerPos+28])
		headerPos += 28
	}
	if r.AETH != nil {
		if length < headerPos+4 {
			df.SetTruncated()
			return fmt.Errorf("invalid AETH header. Length %d is less than %d bytes", length, headerPos+4)
		}
		r.AETH.Syndrome = data[headerPos]
		headerPos++
		r.AETH.MSN = (uint32(data[headerPos]) << 16) | (uint32(data[headerPos+1]) << 8) | uint32(data[headerPos+2])
		headerPos += 3
	}
	if r.AtomicAckETH != nil {
		if length < headerPos+8 {
			df.SetTruncated()
			return fmt.Errorf("invalid AtomicAckETH header. Length %d is less than %d bytes", length, headerPos+8)
		}
		r.AtomicAckETH.OrigRemDt = binary.BigEndian.Uint64(data[headerPos : headerPos+8])
		headerPos += 8
	}
	if r.ImmDt != nil {
		if length < headerPos+4 {
			df.SetTruncated()
			return fmt.Errorf("invalid ImmDt header. Length %d is less than %d bytes", length, headerPos+4)
		}
		r.ImmDt.Data = binary.BigEndian.Uint32(data[headerPos : headerPos+4])
		headerPos += 4
	}
	if r.IETH != nil {
		if length < headerPos+4 {
			df.SetTruncated()
			return fmt.Errorf("invalid IETH header. Length %d is less than %d bytes", length, headerPos+4)
		}
		r.IETH.RKey = binary.BigEndian.Uint32(data[headerPos : headerPos+4])
		headerPos += 4
	}
	if length < headerPos+4 {
		df.SetTruncated()
		return fmt.Errorf("invalid ICRC. Length %d is less than %d bytes", length, headerPos+4)
	}
	r.ICRC = binary.BigEndian.Uint32(data[length-4:])
	r.BaseLayer = layers.BaseLayer{
		Contents: data[:headerPos],
		Payload:  data[headerPos : length-4],
	}
	return nil
}

func (r *RoCEv2) SerializeTo(b gopacket.SerializeBuffer, opts gopacket.SerializeOptions) error {
	payload := b.Bytes()
	copy(r.Payload, payload)
	pbytesLen := 12
	if r.RDETH != nil {
		pbytesLen += 4 // RDETH header size
	}
	if r.DETH != nil {
		pbytesLen += 8 // DETH header size
	}
	if r.RETH != nil {
		pbytesLen += 16 // RETH header size
	}
	if r.AtomicETH != nil {
		pbytesLen += 28 // AtomicETH header size
	}
	if r.AETH != nil {
		pbytesLen += 4 // AETH header size
	}
	if r.AtomicAckETH != nil {
		pbytesLen += 8 // AtomicAckETH header size
	}
	if r.ImmDt != nil {
		pbytesLen += 4 // ImmDt header size
	}
	if r.IETH != nil {
		pbytesLen += 4 // IETH header size
	}
	pbytes, err := b.PrependBytes(pbytesLen)
	if err != nil {
		return err
	}
	pbytes[0] = r.OpCode
	pbytes[1] = 0
	if r.SE {
		pbytes[1] |= 0x80 // Set Solicited Event bit
	}
	if r.M {
		pbytes[1] |= 0x40 // Set MigReq bit
	}
	pbytes[1] |= (r.Pad & 0x03) << 4
	pbytes[1] |= (r.TVer & 0x0f)
	pbytes[2] = byte(r.PKey >> 8)
	pbytes[3] = byte(r.PKey)
	pbytes[4] = r.Resv8
	pbytes[5] = byte(r.DestQP >> 16)
	pbytes[6] = byte(r.DestQP >> 8)
	pbytes[7] = byte(r.DestQP)
	if r.AckReq {
		pbytes[8] = 0x80 // Set AckReq bit
	} else {
		pbytes[8] = 0
	}
	pbytes[8] |= (r.Resv7 & 0x7f)
	pbytes[9] = byte(r.PSN >> 16)
	pbytes[10] = byte(r.PSN >> 8)
	pbytes[11] = byte(r.PSN)
	headerPos := 12
	if r.RDETH != nil {
		pbytes[headerPos] = r.RDETH.Reserve
		headerPos++
		pbytes[headerPos] = byte(r.RDETH.E2ECtx >> 16)
		headerPos++
		pbytes[headerPos] = byte(r.RDETH.E2ECtx >> 8)
		headerPos++
		pbytes[headerPos] = byte(r.RDETH.E2ECtx)
		headerPos++
	}
	if r.DETH != nil {
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.DETH.QKey)
		headerPos += 4
		pbytes[headerPos] = r.DETH.Reserve
		headerPos++
		pbytes[headerPos] = byte(r.DETH.SrcQP >> 16)
		headerPos++
		pbytes[headerPos] = byte(r.DETH.SrcQP >> 8)
		headerPos++
		pbytes[headerPos] = byte(r.DETH.SrcQP)
		headerPos++
	}
	if r.RETH != nil {
		binary.BigEndian.PutUint64(pbytes[headerPos:], r.RETH.VA)
		headerPos += 8
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.RETH.RKey)
		headerPos += 4
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.RETH.DMAlen)
		headerPos += 4
	}
	if r.AtomicETH != nil {
		binary.BigEndian.PutUint64(pbytes[headerPos:], r.AtomicETH.VA)
		headerPos += 8
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.AtomicETH.RKey)
		headerPos += 4
		binary.BigEndian.PutUint64(pbytes[headerPos:], r.AtomicETH.SwapDt)
		headerPos += 8
		binary.BigEndian.PutUint64(pbytes[headerPos:], r.AtomicETH.CmpDt)
		headerPos += 8
	}
	if r.AETH != nil {
		pbytes[headerPos] = r.AETH.Syndrome
		headerPos++
		pbytes[headerPos] = byte(r.AETH.MSN >> 16)
		headerPos++
		pbytes[headerPos] = byte(r.AETH.MSN >> 8)
		headerPos++
		pbytes[headerPos] = byte(r.AETH.MSN)
		headerPos++
	}
	if r.AtomicAckETH != nil {
		binary.BigEndian.PutUint64(pbytes[headerPos:], r.AtomicAckETH.OrigRemDt)
		headerPos += 8
	}
	if r.ImmDt != nil {
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.ImmDt.Data)
		headerPos += 4
	}
	if r.IETH != nil {
		binary.BigEndian.PutUint32(pbytes[headerPos:], r.IETH.RKey)
		headerPos += 4
	}
	copy(r.Contents, pbytes)
	if opts.ComputeChecksums {
		r.ICRC, err = r.ComputeICRC()
		if err != nil {
			return err
		}
	}
	abytes, err := b.AppendBytes(4)
	if err != nil {
		return err
	}
	binary.BigEndian.PutUint32(abytes, r.ICRC)
	return nil
}

func decodeRoCEv2Layer(data []byte, p gopacket.PacketBuilder) error {
	rocev2 := &RoCEv2{}
	err := rocev2.DecodeFromBytes(data, p)
	p.AddLayer(rocev2)
	if err != nil {
		return err
	}
	return p.NextDecoder(gopacket.LayerTypePayload)
}

func (i *icrcChecksum) SetNetworkLayerForICRC(l gopacket.NetworkLayer) error {
	switch v := l.(type) {
	case *layers.IPv4:
		i.pseudoIPHeader = make([]byte, len(v.Contents))
		copy(i.pseudoIPHeader, v.Contents)
		// DSCP && ECN
		i.pseudoIPHeader[1] = byte(0xff)
		// TTL
		i.pseudoIPHeader[8] = byte(0xff)
		// Header Checksum
		i.pseudoIPHeader[10] = byte(0xff)
		i.pseudoIPHeader[11] = byte(0xff)
	case *layers.IPv6:
		i.pseudoIPHeader = make([]byte, len(v.Contents))
		copy(i.pseudoIPHeader, v.Contents)
		// Traffic Class && Flow Label
		i.pseudoIPHeader[0] = i.pseudoIPHeader[0] | 0x0f
		i.pseudoIPHeader[1] = byte(0xff)
		i.pseudoIPHeader[2] = byte(0xff)
		i.pseudoIPHeader[3] = byte(0xff)
		// Hop Limit
		i.pseudoIPHeader[7] = byte(0xff)
	default:
		return fmt.Errorf("cannot use layer type %v for icrc", l.LayerType())
	}
	return nil
}

func (i *icrcChecksum) SetUDPLayerForICRC(udp *layers.UDP) {
	if udp == nil {
		i.pseudoUDPHeader = nil
		return
	}
	i.pseudoUDPHeader = make([]byte, len(udp.Contents))
	copy(i.pseudoUDPHeader, udp.Contents)
	// Checksum
	i.pseudoUDPHeader[6] = byte(0xff)
	i.pseudoUDPHeader[7] = byte(0xff)
}

func (r *RoCEv2) ComputeICRC() (uint32, error) {
	if len(r.icrcChecksum.pseudoIPHeader) == 0 || len(r.icrcChecksum.pseudoUDPHeader) == 0 {
		return 0, fmt.Errorf("headers not set for icrc checksum")
	}

	h := crc32.NewIEEE()
	h.Write(r.icrcChecksum.pseudoIPHeader)
	h.Write(r.icrcChecksum.pseudoUDPHeader)
	h.Write(r.LayerContents())
	h.Write(r.LayerPayload())
	checksum := h.Sum32()

	return checksum, nil
}

//lint:ignore ST1008 Intentional use
func (r *RoCEv2) VerifyChecksum() (error, gopacket.ChecksumVerificationResult) {
	computedICRC, err := r.ComputeICRC()
	if err != nil {
		return err, gopacket.ChecksumVerificationResult{}
	}

	return nil, gopacket.ChecksumVerificationResult{
		Valid:   computedICRC == r.ICRC,
		Correct: computedICRC,
		Actual:  r.ICRC,
	}
}
