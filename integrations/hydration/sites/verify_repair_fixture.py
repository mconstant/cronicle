"""Feed synthetic real-diary transport outputs through the historical runner."""

from copy import deepcopy
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nutrition_repair import DAY, STATUS, DayReader, verify_day
from nutrition_repair_plan import plan_repairs


def read(pages):
    request_ids = set()
    requests = {}
    remaining = iter(pages)

    def call(name, args):
        request_id = args["request_id"]
        if name == DAY:
            assert request_id not in request_ids, "Repeated read UUID"
            request_ids.add(request_id)
            requests[request_id] = next(remaining)
            return {"request_id": request_id, "operation": DAY, "state": "queued"}
        assert name == STATUS, "Expected polling by original request ID"
        return {"request_id": request_id, "operation": DAY, "state": "read_back_verified",
                "result": deepcopy(requests.pop(request_id))}

    result = DayReader(call).day(pages[0]["diary_date"])
    assert not requests and next(remaining, None) is None, "Fixture contains unconsumed pages"
    return result


def main():
    with Path(sys.argv[1]).open(encoding="utf-8") as stream:
        data = json.load(stream)
    before = read(data["before_pages"])
    after = read(data["after_pages"])
    verify_day(before, after, data["writes"])
    catalogue = {(x["name"], x["source"]): x["items"] for x in data["catalogue_by_query"]}
    def search(name, source):
        return catalogue.get((name, source), [])

    manual = data.get("manual", [])
    plan = plan_repairs(before, search, manual)
    expected = [{key: value for key, value in item.items() if key not in {"request_id", "diary_date"}}
                for item in data["writes"]]
    assert plan.records == expected, "Baseline planner did not produce the transport payload"
    rerun = plan_repairs(after, search, manual)
    assert not rerun.records, "Independent readback replan produced writes"
    print(json.dumps({"verified": len(data["writes"]), "rerun_proposals": len(rerun.records)}))


if __name__ == "__main__":
    main()
