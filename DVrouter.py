####################################################
# DVrouter.py
# Name:
# HUID:
#####################################################

import json
from packet import Packet
from router import Router


class DVrouter(Router):
    """Distance vector routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.inf = 16
        # luu thong tin cong ket noi truc tiep va bang vector khoang cach
        self.ports = {}
        self.nb_dvs = {}
        self.dv = {self.addr: 0}
        self.fwd_table = {}
        self.next_hop = {}

    def _recompute(self):
        # tinh lai bang khoang cach va bang chuyen tiep theo bellman-ford
        new_dv = {self.addr: 0}
        new_fwd = {}
        new_hop = {}

        for port, (nb, cost) in self.ports.items():
            if cost < self.inf and (nb not in new_dv or cost < new_dv[nb]):
                new_dv[nb] = cost
                new_fwd[nb] = port
                new_hop[nb] = nb

            nb_vec = self.nb_dvs.get(nb, {})
            for dst, nb_cost in nb_vec.items():
                if dst == self.addr:
                    continue
                total = cost + nb_cost
                if total >= self.inf:
                    continue
                if dst not in new_dv or total < new_dv[dst]:
                    new_dv[dst] = total
                    new_fwd[dst] = port
                    new_hop[dst] = nb

        changed = (new_dv != self.dv) or (new_hop != self.next_hop)
        self.dv = new_dv
        self.fwd_table = new_fwd
        self.next_hop = new_hop
        return changed

    def _send_dv(self):
        # gui distance vector cho hang xom, ap dung poison reverse
        for port, (nb, _) in self.ports.items():
            payload = {}
            for dst, dist in self.dv.items():
                if self.next_hop.get(dst) == nb and dst != nb:
                    payload[dst] = self.inf
                else:
                    payload[dst] = dist
            pkt = Packet(Packet.ROUTING, self.addr, nb, json.dumps(payload))
            self.send(port, pkt)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.fwd_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            if port not in self.ports:
                return
            sender = packet.src_addr
            recv_dv = json.loads(packet.content)
            # cap nhat khi vector nhan duoc co thay doi
            if self.nb_dvs.get(sender) != recv_dv:
                self.nb_dvs[sender] = recv_dv
                if self._recompute():
                    self._send_dv()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.ports[port] = (endpoint, cost)
        self._recompute()
        self._send_dv()

    def handle_remove_link(self, port):
        """Handle removed link."""
        # xoa cong va du lieu cua hang xom khi mat ket noi
        if port in self.ports:
            nb, _ = self.ports.pop(port)
            self.nb_dvs.pop(nb, None)
            self._recompute()
            self._send_dv()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._send_dv()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter(addr={self.addr}, dv={self.dv})"
