# /// script
# dependencies = [
#     "confluent-kafka==2.14.2",
# ]
# requires-python = ">=3.13"
# ///

import argparse
from confluent_kafka import Consumer, KafkaError, KafkaException


def decode(value):
    if value is None:
        return None

    return value.decode("utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bootstrap", default="localhost:19092")
    parser.add_argument("--topic", default="quickstart")
    parser.add_argument("--group", default="quickstart-consumers")
    parser.add_argument(
        "--offset-reset",
        choices=["earliest", "latest"],
        default="earliest",
    )

    args = parser.parse_args()

    consumer = Consumer({
        "bootstrap.servers": args.bootstrap,
        "group.id": args.group,
        "auto.offset.reset": args.offset_reset,
        "enable.auto.commit": True,
    })

    consumer.subscribe([args.topic])

    print(f"Kuunnellaan topicia '{args.topic}'.")
    print(f"Consumer group: '{args.group}'.")
    print("Lopeta consumer näppäinyhdistelmällä Ctrl+C.")

    try:
        while True:
            message = consumer.poll(timeout=1.0)

            if message is None:
                continue

            if message.error():
                if message.error().code() == KafkaError._PARTITION_EOF:
                    continue

                raise KafkaException(message.error())

            key = decode(message.key())
            value = decode(message.value())

            print(
                f"topic={message.topic()} "
                f"partition={message.partition()} "
                f"offset={message.offset()} "
                f"key={key!r} "
                f"value={value!r}"
            )

    except KeyboardInterrupt:
        print("\nConsumer pysäytetään.")

    finally:
        consumer.close()


if __name__ == "__main__":
    main()