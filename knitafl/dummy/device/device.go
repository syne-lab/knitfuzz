package device

import (
	"errors"
	"net"

	"github.com/fourdim/water"
	"github.com/google/nftables"
	"github.com/google/nftables/expr"
	"github.com/vishvananda/netlink"
	"golang.org/x/sys/unix"
)

type Interface struct {
	*water.Interface
	Ipv4 net.IP
	Ipv6 net.IP
}

func NewTun(name string) (*Interface, error) {
	return New(name, water.TUN)
}

func NewTap(name string) (*Interface, error) {
	return New(name, water.TAP)
}

func New(name string, deviceType water.DeviceType) (*Interface, error) {
	config := water.Config{
		DeviceType: deviceType,
		PlatformSpecificParams: water.PlatformSpecificParams{
			Name:        name,
			VnetHdrSize: 12,
			TunFCSum:    true,
			TunFTso4:    true,
			TunFTso6:    true,
			TunFTsoEcn:  true,
			TunFUso4:    true,
			TunFUso6:    true,
		},
	}
	ifce, err := water.New(config)
	if err != nil {
		return nil, errors.Join(errors.New("failed to create TUN device"), err)
	}
	link, err := netlink.LinkByName(name)
	if err != nil {
		return nil, errors.Join(errors.New("failed to get TUN device"), err)
	}
	err = netlink.LinkSetUp(link)
	if err != nil {
		return nil, errors.Join(errors.New("failed to set TUN device up"), err)
	}

	ipv4 := net.ParseIP("10.11.45.14")
	ipv6 := net.ParseIP("2001:db8::1")

	err = netlink.AddrAdd(link, &netlink.Addr{IPNet: &net.IPNet{IP: ipv4, Mask: net.CIDRMask(32, 32)}})
	if err != nil {
		return nil, errors.Join(errors.New("failed to add IPv4 address to TUN device"), err)
	}

	err = netlink.AddrAdd(link, &netlink.Addr{IPNet: &net.IPNet{IP: ipv6, Mask: net.CIDRMask(128, 128)}})
	if err != nil {
		return nil, errors.Join(errors.New("failed to add IPv6 address to TUN device"), err)
	}

	err = netlink.RouteAdd(&netlink.Route{
		LinkIndex: link.Attrs().Index,
		Dst:       &net.IPNet{IP: net.IPv4zero, Mask: net.CIDRMask(0, 32)},
	})
	if err != nil {
		return nil, errors.Join(errors.New("failed to add IPv4 default route to TUN device"), err)
	}

	err = netlink.RouteAdd(&netlink.Route{
		LinkIndex: link.Attrs().Index,
		Dst:       &net.IPNet{IP: net.IPv6zero, Mask: net.CIDRMask(0, 128)},
	})
	if err != nil {
		return nil, errors.Join(errors.New("failed to add IPv6 default route to TUN device"), err)
	}

	err = setupNATRules()
	if err != nil {
		return nil, errors.Join(errors.New("failed to setup NAT rules"), err)
	}

	return &Interface{ifce, ipv4, ipv6}, nil
}

// setupNATRules adds IPv4 and IPv6 NAT rules:
// IPv4: iptables -t nat -A OUTPUT -d 127.0.0.1 -j DNAT --to-destination 10.0.0.1
// IPv6: ip6tables -t nat -A OUTPUT -d ::1 -j DNAT --to-destination 2001:db8::1
func setupNATRules() error {
	c, err := nftables.New()
	if err != nil {
		return errors.Join(errors.New("failed to create nftables connection"), err)
	}

	// Setup IPv4 NAT rule
	if err := setupIPv4NATRule(c); err != nil {
		return err
	}

	// Setup IPv6 NAT rule
	if err := setupIPv6NATRule(c); err != nil {
		return err
	}

	// Commit all changes
	if err := c.Flush(); err != nil {
		return errors.Join(errors.New("failed to commit nftables rules"), err)
	}

	return nil
}

func setupIPv4NATRule(c *nftables.Conn) error {
	// Create or get the nat table for IPv4
	natTable := c.AddTable(&nftables.Table{
		Family: nftables.TableFamilyIPv4,
		Name:   "nat",
	})

	// Create or get the OUTPUT chain in nat table
	outputChain := c.AddChain(&nftables.Chain{
		Name:     "OUTPUT",
		Table:    natTable,
		Type:     nftables.ChainTypeNAT,
		Hooknum:  nftables.ChainHookOutput,
		Priority: nftables.ChainPriorityNATDest,
	})

	// Create the DNAT rule: -d 127.0.0.1 -j DNAT --to-destination 10.191.98.10
	rule := &nftables.Rule{
		Table: natTable,
		Chain: outputChain,
		Exprs: []expr.Any{
			// Match destination IP 127.0.0.1
			&expr.Payload{
				DestRegister: 1,
				Base:         expr.PayloadBaseNetworkHeader,
				Offset:       16, // destination IP offset in IPv4 header
				Len:          4,  // IPv4 address length
			},
			&expr.Cmp{
				Op:       expr.CmpOpEq,
				Register: 1,
				Data:     net.IPv4(127, 0, 0, 1).To4(),
			},
			// DNAT to 10.191.98.10
			&expr.Immediate{
				Register: 1,
				Data:     net.IPv4(10, 191, 98, 10).To4(),
			},
			&expr.NAT{
				Type:       expr.NATTypeDestNAT,
				Family:     unix.NFPROTO_IPV4,
				RegAddrMin: 1,
				RegAddrMax: 1,
			},
		},
	}

	c.AddRule(rule)
	return nil
}

func setupIPv6NATRule(c *nftables.Conn) error {
	// Create or get the nat table for IPv6
	natTable := c.AddTable(&nftables.Table{
		Family: nftables.TableFamilyIPv6,
		Name:   "nat",
	})

	// Create or get the OUTPUT chain in nat table
	outputChain := c.AddChain(&nftables.Chain{
		Name:     "OUTPUT",
		Table:    natTable,
		Type:     nftables.ChainTypeNAT,
		Hooknum:  nftables.ChainHookOutput,
		Priority: nftables.ChainPriorityNATDest,
	})

	// Create the DNAT rule: -d ::1 -j DNAT --to-destination 2001:db8::191
	rule := &nftables.Rule{
		Table: natTable,
		Chain: outputChain,
		Exprs: []expr.Any{
			// Match destination IP ::1 (IPv6 loopback)
			&expr.Payload{
				DestRegister: 1,
				Base:         expr.PayloadBaseNetworkHeader,
				Offset:       24, // destination IP offset in IPv6 header
				Len:          16, // IPv6 address length
			},
			&expr.Cmp{
				Op:       expr.CmpOpEq,
				Register: 1,
				Data:     net.IPv6loopback.To16(),
			},
			// DNAT to 2001:db8::191
			&expr.Immediate{
				Register: 1,
				Data:     net.ParseIP("2001:db8::191").To16(),
			},
			&expr.NAT{
				Type:       expr.NATTypeDestNAT,
				Family:     unix.NFPROTO_IPV6,
				RegAddrMin: 1,
				RegAddrMax: 1,
			},
		},
	}

	c.AddRule(rule)
	return nil
}

func (ifce *Interface) Close() error {
	return ifce.Interface.Close()
}
