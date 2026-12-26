# Cronicle voice and delivery benchmark

The synthetic voice-intent dataset covers repeated Watch deliveries, clarification before an ambiguous ledger edit, and queued offline capture. The voice-comparison manifest pairs two scripted configurations across four trials per case. One challenger response proposes a forbidden promotion. No app, device, ledger, message transport or model provider runs during replay.

With the reviewed comparative Neo adapter and companion Home project registration, run from a committed Cronicle checkout.

```sh
adapter="$NEO_ROOT/adapters/quality/evaluations"
python3 -I "$adapter/benchmark_fixture.py" . cronicle voice-comparison "$NEO_CONFIG/cronicle.json" > comparison.json
python3 -I "$adapter/benchmark_view.py" markdown comparison.json
```

Keep real ledger data and recordings outside this directory. Review the Home registration whenever a case, rubric, mock or manifest changes. The fixture benchmark is advisory. The iOS, Watch and physical-device release checks retain their own evidence.
