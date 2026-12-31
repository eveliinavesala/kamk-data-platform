# /// script
# dependencies = [
#     "requests",
#     "fastavro",
# ]
# requires-python = ">=3.13"
# ///

import argparse
import json
import requests
from fastavro.validation import validate, ValidationError
from fastavro import parse_schema


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--registry",
        default="http://localhost:18081",
        help="Schema Registry URL",
    )
    parser.add_argument(
        "--subject",
        default="cars-value",
        help="Schema Registry subject",
    )
    parser.add_argument(
        "--value",
        required=True,
        help="JSON viesti",
    )

    args = parser.parse_args()

    # Hae viimeisin skeema
    response = requests.get(
        f"{args.registry}/subjects/{args.subject}/versions/latest"
    )
    response.raise_for_status()

    schema_response = response.json()

    # Registry palauttaa skeeman merkkijonona
    schema = json.loads(schema_response["schema"])
    schema = parse_schema(schema)

    # Käyttäjän syöte
    message = json.loads(args.value)

    try:
        validate(message, schema)
        print("✅ Viesti on skeeman mukainen.")
    except ValidationError as e:
        print("❌ Viesti ei noudata skeemaa.")
        print(f"Virhe: {e}")

if __name__ == "__main__":
    main()