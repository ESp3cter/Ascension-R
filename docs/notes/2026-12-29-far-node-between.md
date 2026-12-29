# Two players over a node that is far away

The first community node on the internet was a server 265 ms (there and back) from this PC. Players came in over it, and
the first match over it ended after 6 s: "node 1 failed host cutoff: RTT = 592", "Lost Contact With Host 13:88:12".

## The game's limit

The host puts out a player whose round trip stays over `HostCutoffRTT` for `HostCutoffSeconds`: 400 ms and 5 s, from the
constructor of those settings (0x00142A00, the object at 0x008BF848, +0x58 and +0x5C). func_0051A530 reads them from the
TSS block ProtocolConfig, version 2: `Game` has PacketSendRateGood and PacketSendRateBad, `Interface` all the others
(TargetKbps, BadRTT, the Quality steps, HostCutoffRTT, ...). We had no such block. online/tss/ProtocolConfig.json now
sets HostCutoffRTT to 1000 and nothing else: the icon for a bad connection still comes at 400. The host decides, so it is
the host's version that counts.

It does not make the way shorter: half a second goes by before the other's move is seen. It is for the player to say
that this is not worth playing.

## The quickest node between

Two nodes that do not reach each other went through the one that had introduced them. Now a node times its pings
(`Peer.rtt`), tells the others how far each node is from it (`rtt` in the list of `peers`), and goes through the node
with the shortest way in all; looked at every 5 s, changed for at least 20 ms and a fifth less, and never in a match or
while a world is agreed on. The hello that goes the new way takes the other side along. A node up to 0.7.3 tells no times:
300 ms are taken for a stretch nobody told. What a node says of its times is believed.

## Runs

- Two real games over a node of this PC with a made-up delay, 535 ms between the players: put out after 6 s with 400
  (twice), and with 1000 a match that ran until it was stopped. The value was read in both games' memory.
- The same two over the server on the internet, 500 to 520 ms: put out twice before (once with the block under the wrong
  name), and then a match that ran for two minutes, over 6,000 datagrams each way.
- tests/test_mp_nat.py: a far node first and a near one later; both players change to the near one, once. Not tried
  with two servers on the internet.
