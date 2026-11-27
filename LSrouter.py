####################################################
# LSrouter.py
# Name:
# HUID:
#####################################################

import heapq
import json
from packet import Packet
from router import Router


class LSrouter(Router):
    """Link state routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        # luu danh sach cong ket noi, co so du lieu link state va bang chuyen tiep
        self.ports = {}
        self.seq = 0
        self.lsdb = {self.addr: (0, {})}
        self.fwd_table = {}

    def _run_dijkstra(self):
        # chay dijkstra tim duong di ngan nhat tu router hien tai
        dist = {self.addr: 0}
        first_hop = {}
        visited = set()
        pq = [(0, self.addr)]

        while pq:
            cur_d, u = heapq.heappop(pq)
            if u in visited:
                continue
            visited.add(u)

            entry = self.lsdb.get(u)
            if not entry:
                continue
            _, adj = entry
            for v, w in adj.items():
                nd = cur_d + w
                if v not in dist or nd < dist[v]:
                    dist[v] = nd
                    first_hop[v] = v if u == self.addr else first_hop[u]
                    heapq.heappush(pq, (nd, v))

        nb_port = {nb: p for p, (nb, _) in self.ports.items()}
        new_fwd = {}
        for dst, hop in first_hop.items():
            if hop in nb_port:
                new_fwd[dst] = nb_port[hop]
        self.fwd_table = new_fwd

    def _broadcast_lsa(self):
        # dong goi va gui link state cua ban than cho cac hang xom
        my_links = {nb: cost for nb, cost in self.ports.values()}
        self.lsdb[self.addr] = (self.seq, my_links)
        content = json.dumps({"seq": self.seq, "links": my_links})
        for port, (nb, _) in self.ports.items():
            pkt = Packet(Packet.ROUTING, self.addr, nb, content)
            self.send(port, pkt)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.fwd_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            origin = packet.src_addr
            if origin == self.addr:
                return
            data = json.loads(packet.content)
            seq = data["seq"]
            links = data["links"]

            old = self.lsdb.get(origin)
            # chi nhan goi tin co sequence number moi hon
            if old is None or seq > old[0]:
                topo_changed = (old is None) or (old[1] != links)
                self.lsdb[origin] = (seq, links)
                if topo_changed:
                    self._run_dijkstra()
                for p, (nb, _) in self.ports.items():
                    if p != port:
                        fwd_pkt = Packet(Packet.ROUTING, origin, nb, packet.content)
                        self.send(p, fwd_pkt)

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.ports[port] = (endpoint, cost)
        self.seq += 1
        self._broadcast_lsa()
        self._run_dijkstra()

    def handle_remove_link(self, port):
        """Handle removed link."""
        # xoa cong khi ngat ket noi va phat lai link state
        if port in self.ports:
            self.ports.pop(port)
            self.seq += 1
            self._broadcast_lsa()
            self._run_dijkstra()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.seq += 1
            self._broadcast_lsa()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"LSrouter(addr={self.addr}, fwd={self.fwd_table})"
