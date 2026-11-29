from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import OVSSwitch, RemoteController
from mininet.link import TCLink
from mininet.cli import CLI


class CNNPTopology(Topo):

    def build(self):

        for domain in range(1, 4):

            core_num = (domain - 1) * 4 + 1

            core = self.addSwitch(
                f'sw{core_num}',
                protocols='OpenFlow13',
                failMode='secure'
            )

            access_switches = []

            for i in range(2, 5):

                sw_num = (domain - 1) * 4 + i

                access = self.addSwitch(
                    f'sw{sw_num}',
                    protocols='OpenFlow13',
                    failMode='secure'
                )

                access_switches.append(access)
                self.addLink(core, access, cls=TCLink, bw=10)

            for h in range(1, 5):

                host_num = (domain - 1) * 4 + h

                host = self.addHost(
                    f'h{host_num}',
                    ip=f'10.0.{domain}.{h}/24'
                )

                switch_index = min(h - 1, 2)

                self.addLink(
                    host,
                    access_switches[switch_index],
                    cls=TCLink,
                    bw=10
                )


if __name__ == '__main__':

    topo = CNNPTopology()

    net = Mininet(
        topo=topo,
        switch=OVSSwitch,
        link=TCLink,
        controller=None,
        autoSetMacs=True,
        autoStaticArp=False
    )

    # Connect all switches to the Ryu controller
    net.addController(
        'c0',
        controller=RemoteController,
        ip='127.0.0.1',
        port=6653
    )

    net.start()

    print('\n========== CNNP NETWORK ==========')
    print('Domains: 3')
    print('OVS Switches: 12')
    print('Hosts: 12')
    print('Access/Core bandwidth: 10 Mbps')
    print('OpenFlow: 1.3')
    print('Controller: Ryu 4.34')
    print('Controller address: 127.0.0.1:6653')
    print('Inter-domain GRE: Configured separately')
    print('==================================\n')

    try:
        CLI(net)
    finally:
        net.stop()
