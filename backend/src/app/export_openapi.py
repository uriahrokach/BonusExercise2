"""Print the OpenAPI schema; `npm run gen:api` turns it into TypeScript types."""

import json

from app.main import app

if __name__ == "__main__":
    print(json.dumps(app.openapi()))
