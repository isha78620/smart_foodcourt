
import app.main
from app.routes.admin import analytics

print("MAIN FILE:")
print(app.main.__file__)

print("\nROUTES DEFINED IN analytics.py:")

for route in analytics.router.routes:
    print(
        "Path:", route.path,
        "| Methods:", getattr(route, "methods", None),
        "| Function:", getattr(route, "endpoint", None).__name__
    )

print("\nROUTES REGISTERED IN MAIN APP:")

for route in app.main.app.routes:
    path = getattr(route, "path", "")

    if "analytics" in path.lower():
        print(
            "Path:", path,
            "| Methods:", getattr(route, "methods", None)
        )

print("\nTOTAL REGISTERED ROUTES:", len(app.main.app.routes))
