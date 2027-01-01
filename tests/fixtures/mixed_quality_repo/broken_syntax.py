# Intentional syntax error fixture for partial-parse accounting
def broken_handler(order_id: str:
    if order_id == "":
        return None
    return order_id
