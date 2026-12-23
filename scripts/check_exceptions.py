import datetime, sys, yaml

data = yaml.safe_load(open(".trivy-exceptions.yaml", encoding="utf-8")) or {}
today = datetime.date.today()
for item in data.get("exceptions", []):
    exp = datetime.date.fromisoformat(str(item["expires_on"]))
    if exp < today:
        print(f"Expired exception: {item['cve']} ({exp})")
        sys.exit(1)
    for k in ("cve", "reason", "owner"):
        if not item.get(k):
            print(f"Missing {k} on exception")
            sys.exit(1)
print("Exceptions valid.")
