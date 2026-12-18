import csv
import sys
with open("visits.csv") as file:
    visits = {row["Day"]: row["Visits"] for row in csv.DictReader(file)}
day = sys.argv[1]
if day not in visits:
    sys.exit(f"No data for {day}. Try Monday to Friday.")
print(f"{day}: {visits[day]} visits")
