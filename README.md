# P2Pool Lab app store for umbrelOS

A personal umbrelOS community app store for a testnet5 P2Pool setup.

| App | What it does |
| --- | --- |
| P2Pool Lab | A shortcut tile to the P2Pool Lab dashboard on port 8295. The lab itself runs outside umbrelOS. |
| P2Poolv2 Testnet | P2Poolv2 0.18.0 on testnet5, using the P2Pool Lab's Bitcoin node through the lab's relay. Stratum on port 3337. |

P2Poolv2 Testnet needs the P2Pool Lab in `/home/umbrel/p2pool-lab` with its relay, which creates the
private Docker network `p2pool-lab-rpc`. The app reads the lab's RPC cookie and miner settings read-only
when it starts, so no credentials or addresses are stored in this repository.

Add the store in umbrelOS under App Store, then the ⋯ menu, then Community App Stores.

## Updating an app

An umbrelOS app update copies only `docker-compose.yml` and `umbrel-app.yml` into the installed app.
Changes to the Grafana dashboards reach an installed app only when it is reinstalled.

## Tests

```sh
python -m unittest discover -s tests -v
```

The tests need Docker and Docker Compose 2.23.1 or newer.

## Credits

P2Poolv2 Testnet runs [P2Poolv2](https://github.com/p2poolv2/p2poolv2), and its Grafana dashboards are adapted from P2Poolv2's.
Their license is in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
