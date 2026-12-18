import math
from collections.abc import Mapping
from datetime import date, datetime
from typing import cast


class FormatError(ValueError):
    def __init__(self, where: str, message: str) -> None:
        super().__init__(f"{where}: {message}")
        self.where = where


class Fields:
    def __init__(self, data: object, where: str) -> None:
        if not isinstance(data, Mapping):
            raise FormatError(where, f"expected a table or object, got {type(data).__name__}")
        self._data = cast(Mapping[str, object], data)
        self._where = where
        self._seen: set[str] = set()

    @property
    def where(self) -> str:
        return self._where

    def _get(self, key: str) -> object:
        self._seen.add(key)
        return self._data.get(key)

    def _error(self, key: str, message: str) -> FormatError:
        return FormatError(self._where, f"{key!r} {message}")

    def opt_text(self, key: str) -> str | None:
        value = self._get(key)
        if value is None or isinstance(value, str):
            return value
        raise self._error(key, f"must be a string, got {type(value).__name__}")

    def text(self, key: str) -> str:
        value = self.opt_text(key)
        if value is None:
            raise self._error(key, "is missing")
        return value

    def opt_choice[T: str](self, key: str, options: tuple[T, ...], default: T) -> T:
        return default if self.opt_text(key) is None else self.choice(key, options)

    def choice[T: str](self, key: str, options: tuple[T, ...]) -> T:
        value = self.text(key)
        for option in options:
            if value == option:
                return option
        raise self._error(key, f"must be one of {', '.join(options)}, got {value!r}")

    def opt_number(self, key: str, *, non_negative: bool = False) -> float | None:
        value = self._get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise self._error(key, f"must be a number, got {type(value).__name__}")
        number = float(value)
        if not math.isfinite(number):
            raise self._error(key, "must be a finite number")
        if non_negative and number < 0:
            raise self._error(key, f"must not be negative, got {number}")
        return number

    def number(self, key: str, *, non_negative: bool = False) -> float:
        value = self.opt_number(key, non_negative=non_negative)
        if value is None:
            raise self._error(key, "is missing")
        return value

    def count(self, key: str, *, positive: bool = False, default: int | None = None) -> int:
        value = self._get(key)
        if value is None and default is not None:
            return default
        if value is None:
            raise self._error(key, "is missing")
        if isinstance(value, bool) or not isinstance(value, int):
            raise self._error(key, f"must be a whole number, got {type(value).__name__}")
        if value < (1 if positive else 0):
            raise self._error(key, f"must be {'more than 0' if positive else '0 or more'}, got {value}")
        return value

    def text_list(self, key: str) -> list[str]:
        value = self._get(key)
        if value is None:
            raise self._error(key, "is missing")
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise self._error(key, "must be a list of strings")
        return cast(list[str], value)

    def text_map(self, key: str) -> dict[str, str]:
        value = self._get(key)
        if value is None:
            raise self._error(key, "is missing")
        if not isinstance(value, Mapping) or not all(isinstance(v, str) for v in value.values()):
            raise self._error(key, "must be a table of strings")
        return dict(cast(Mapping[str, str], value))

    def tables(self) -> dict[str, "Fields"]:
        return {key: self.table(key) for key in list(self._data)}

    def flag(self, key: str, default: bool | None = None) -> bool:
        value = self._get(key)
        if value is None and default is not None:
            return default
        if isinstance(value, bool):
            return value
        if value is None:
            raise self._error(key, "is missing")
        raise self._error(key, f"must be true or false, got {type(value).__name__}")

    def opt_timestamp(self, key: str) -> datetime | None:
        value = self._get(key)
        if value is None:
            return None
        if not isinstance(value, datetime):
            raise self._error(key, f"must be a date and time, got {type(value).__name__}")
        if value.utcoffset() is None:
            raise self._error(key, "must carry a UTC offset (D7)")
        return value

    def timestamp(self, key: str) -> datetime:
        value = self.opt_timestamp(key)
        if value is None:
            raise self._error(key, "is missing")
        return value

    def opt_day(self, key: str) -> date | None:
        value = self._get(key)
        if value is None:
            return None
        if isinstance(value, datetime) or not isinstance(value, date):
            raise self._error(key, f"must be a date, got {type(value).__name__}")
        return value

    def opt_table(self, key: str) -> "Fields | None":
        value = self._get(key)
        if value is None:
            return None
        return Fields(value, f"{self._where} [{key}]")

    def table(self, key: str) -> "Fields":
        value = self.opt_table(key)
        if value is None:
            raise self._error(key, "is missing")
        return value

    def done(self) -> None:
        unknown = sorted(set(self._data) - self._seen)
        if unknown:
            raise FormatError(self._where, f"unknown keys: {', '.join(unknown)}")
