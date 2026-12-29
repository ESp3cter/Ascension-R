# Nobody online: DHT nodes with an id made for the key

A launcher here showed 0 players online for minutes, while `mp_status.py` counted four addresses. Its log:

    dht: 24 nodes asked, 12 answered, 8 peers under the key, 11.9 s
    dht: 8 nodes asked, 8 answered, 0 peers under the key, 0.6 s     (and so on, every 30 s)

A lookup asks ever closer nodes to the key and ends when the eight closest have answered. Those eight had ids with 80
bits and more in common with the key. Among the DHT's nodes the closest to any key have some 20 to 23. They are there
for every key tried, also ones made up for the test, so the ids are made for the key a node is asked for:

| key | gave neither peers nor nodes: common bits | gave some |
|---|---|---|
| ours | 123 121 82 82 80 80 | 121 120, then 23 and less |
| `test-key/a` | 122 121 120 120 120 120 120 22 | 21 and less |
| `test-key/b` | 123 82 82 81 0 0 | 22 and less |

Two things went wrong with them:

- they were kept in `dht-nodes.json` and asked first, so the next lookups ended on the eight at once, with nothing;
- an announce goes to the eight closest, here to them: "announced to 8 of 8 nodes", and nobody could find it there.

## What it does now (`mp_dht.py`)

An id with 48 bits or more in common with the key is taken as made for it. Such a node is still asked, 16 of them at
most, for one or two do hold peers. But a lookup ends on the eight closest of the others that gave peers or nodes, it
announces to those (and to the made-up ones that gave something), and the made-up ones are not kept.

## Checked

- From a copy of that launcher's kept list, three lookups each: 0 addresses before, 4 after, in 13 to 15 s.
- On the real DHT under random keys, 0.7.3 and this one, each announcing for each: found in 4 of 4 for all four pairs.
  The announced address came back at 1 to 7 ports for 0.7.3's announces and at 3 to 11 for this one's (the router here
  gives a port for each node asked, so that is about how many nodes had kept it).
- `tests/test_mp_dht.py` has a DHT with 5, 8 and 40 such nodes; without the change it fails.

How often players met this is not known. In one long report of #80, 3 of 80 lookups had ended at eight nodes with nothing.
A node behind a router that maps by destination still needs another node's help to be reached; that is as before.
