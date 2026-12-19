"""A local practice helper. Run with py -3 practice/check_work.py."""


def main():
    try:
        if __package__:
            from . import first_steps
        else:
            import first_steps
    except SyntaxError as error:
        print(f"Check line {error.lineno} of first_steps.py. Look at quotes, colons and indentation.")
        return
    except Exception as error:
        print(f"Cannot load first_steps.py ({type(error).__name__}). Run that file first.")
        return

    count = getattr(first_steps, "manual_count", None)
    if not callable(count):
        print("Next step: add def manual_count(statuses): to practice/first_steps.py.")
        print('Count "review" entries with a loop and return the count. See practice/START_RU.md.')
        return

    cases = [
        ([], 0),
        (["routed"], 0),
        (["review"], 1),
        (["routed", "review", "routed"], 1),
        (["review", "review", "routed", "review"], 3),
    ]
    for statuses, expected in cases:
        try:
            actual = count(statuses.copy())
        except Exception as error:
            print(f"Check manual_count({statuses!r}). Python reported {type(error).__name__}.")
            print("Check the initial counter and the indentation of the loop and return.")
            return
        if type(actual) is not int or actual != expected:
            print(f"manual_count({statuses!r}) returned {actual!r}. Expected {expected}.")
            print('Start at zero, add one for each "review" and return an integer after the loop.')
            return

    print(f"Well done! manual_count passed all {len(cases)} checks.")


if __name__ == "__main__":
    main()
