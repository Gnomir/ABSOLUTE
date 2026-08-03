from collections import OrderedDict
from typing import Dict, Any

def _fifo_set(store: OrderedDict, max_size: int, key: str, val: Dict[str, Any]) -> None:
    """Helper to maintain a FIFO bounded dictionary."""
    if key in store:
        del store[key]
    if len(store) >= max_size:
        store.popitem(last=False)
    store[key] = val
