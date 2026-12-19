def automatic_share(statuses):
    if len(statuses) == 0:
        return 0.0

    routed_count = 0
    for status in statuses:
        if status == "routed":
            routed_count = routed_count + 1
    return routed_count / len(statuses)


# Your turn: define manual_count(statuses) here.
# Return the number of "review" entries, even for an empty list.


if __name__ == "__main__":
    tickets = ["routed", "review", "routed"]
    print(f"Automatic share: {automatic_share(tickets):.1%}")
    print(f"Empty list: {automatic_share([]):.1%}")
