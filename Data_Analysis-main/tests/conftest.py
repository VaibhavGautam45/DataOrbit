"""Shared pytest fixtures for DataOrbit offline test suite."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def sample_sales_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Date": [
                "2024-01-05", "2024-01-15", "2024-02-10",
                "2024-02-20", "2024-03-05", "2024-03-18",
            ],
            "Product": ["Laptop", "Headphones", "Laptop", "Desk Chair", "Smartphone", "Laptop"],
            "Category": ["Electronics", "Electronics", "Electronics", "Furniture", "Electronics", "Electronics"],
            "City": ["North", "South", "North", "East", "North", "South"],
            "Quantity": [1, 2, 2, 1, 3, 1],
            "UnitPrice": [1200.0, 150.0, 1200.0, 220.0, 800.0, 1200.0],
            "Revenue": [1200.0, 300.0, 2400.0, 220.0, 2400.0, 1200.0],
        }
    )


@pytest.fixture
def messy_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 4, 6],
            "name": [" Alice ", "Bob", "N/A", "Charlie", "Charlie", None],
            "amount": ["100", "200", "C", "400", "400", "50000"],
            "event_date": ["2024-01-01", "2024-01-02", "not_a_date", "2024-01-04", "2024-01-04", "2024-01-06"],
            "constant_col": ["X", "X", "X", "X", "X", "X"],
            "price": [10.0, 20.0, -5.0, 40.0, 40.0, 5000.0],
        }
    )
