import math
from typing import Any, Dict, Iterable, Iterator, List, Literal, Optional, Tuple, Union, get_args

import numpy as np
import pandas as pd

LogRow = Dict[str, Dict[str, Any]]
"""
    Type of log row: *{Namespace: {Column: Value}}*
"""

LogFormat = Literal["Parquet", "CSV", "CSV-Semicolon", "Excel"]
"""
    Output formats of the log files
"""

DEFAULT_LOG_FORMAT: LogFormat = "CSV"  #: Default output format of the log files

LOG_EXTENSIONS: Dict[str, str] = {"Parquet": ".parquet", "CSV": ".csv", "CSV-Semicolon": ".csv", "Excel": ".xlsx"}  #: File extension of formats

CSV_SEPARATORS: Dict[str, str] = {"CSV": ",", "CSV-Semicolon": ";"}  #: Column separator of CSV formats

LogDtype = Dict[str, Dict[str, Any]]
"""
    Type of column types to force while loading: *{Namespace: {Column: Type}}*
"""

COLUMN_LEVELS = ["Namespace", "Column"]  #: Names of the column levels
INDEX_NAME = "RowIndex"                  #: Name of the row index


def log_extension(log_format: LogFormat) -> str:
    """
        This method provides the file extension of the given log format.

        :param log_format: Log format
        :return: File extension (e.g., *.parquet*)
    """
    if log_format not in LOG_EXTENSIONS:
        raise ValueError(f"Unknown log format: {log_format}. Expected one of {list(get_args(LogFormat))}.")

    return LOG_EXTENSIONS[log_format]


def update(source: LogRow, target: LogRow):
    """
        This method updates the **`Source`** with given **`Target`**

        :param source: Source to be updated
        :param target: Target
        :return: Nothing
    """
    for namespace in target:
        if namespace not in source:
            source[namespace] = target[namespace]
        else:
            source[namespace].update(target[namespace])


def _is_missing(value: Any) -> bool:
    """
        This method checks whether the given cell value is missing (i.e., *None* or *NaN*).

        :param value: Cell value
        :return: Whether the value is missing
    """
    return value is None or (isinstance(value, float) and math.isnan(value))


class LogTable:
    """
        **LogTable** keeps the logs as a single table whose rows are the log rows (i.e., *RowIndex*) and whose columns
        are *(Namespace, Column)* pairs. The namespaces separate the logs of different components (e.g., *Session*,
        opponent models, loggers) that may use the same column names.

        The rows are kept as dictionaries while logging, and the table is converted into a *pandas.DataFrame* only when
        it is read. Thus, logging is cheap and the analysis can be vectorized.

        :Example:
            Logging and reading

            >>> log = LogTable(["Session"])
            >>> log.append({"Session": {"Round": 0, "Who": "A"}})
            >>> log.update({"Estimator": {"RMSE": 0.2}})          # Updates the last row
            >>> log.to_data_frame("Session")                       # Columns of a namespace
            >>> log.merge(["Session", "Estimator"])                # Columns of namespaces as "Namespace.Column"
            >>> log.save("session.parquet", "Parquet")
            >>> log = LogTable.load("session.parquet", "Parquet")
    """
    namespaces: List[str]                   #: Ordered list of namespaces
    _rows: Optional[List[LogRow]]           #: Log rows, None if they are not extracted from the data frame yet
    _frame: Optional[pd.DataFrame]          #: Cached data frame, None if it is outdated

    def __init__(self, namespaces: Optional[Iterable[str]] = None):
        """
            Constructor

            :param namespaces: Initial namespaces, *default None*
        """
        self.namespaces = []
        self._rows = []
        self._frame = None

        for namespace in namespaces or []:
            self.__add_namespace(namespace)

    # ----------------------------------------------------------------------------------------------------------------
    # Internal representation
    # ----------------------------------------------------------------------------------------------------------------

    def __add_namespace(self, namespace: str):
        """
            Add the namespace if it does not exist.

            :param namespace: Namespace
            :return: Nothing
        """
        if namespace not in self.namespaces:
            self.namespaces.append(namespace)

    def __rows(self) -> List[LogRow]:
        """
            Provide the mutable log rows. The cached data frame is dropped, since the rows may be changed.

            :return: Log rows
        """
        if self._rows is None:
            self._rows = self.__frame_to_rows(self._frame)

        self._frame = None

        return self._rows

    def __frame(self) -> pd.DataFrame:
        """
            Provide the data frame. It is created from the log rows if it is outdated.

            :return: Data frame with *(Namespace, Column)* columns
        """
        if self._frame is None:
            self._frame = self.__rows_to_frame(self._rows, self.namespaces)

        return self._frame

    @staticmethod
    def __rows_to_frame(rows: List[LogRow], namespaces: List[str]) -> pd.DataFrame:
        """
            Convert the log rows into a data frame.

            :param rows: Log rows
            :param namespaces: Ordered namespaces
            :return: Data frame
        """
        columns: Dict[Tuple[str, str], list] = {}

        for row_index, row in enumerate(rows):
            for namespace, values in row.items():
                for column, value in values.items():
                    key = (namespace, column)

                    if key not in columns:
                        columns[key] = [None] * len(rows)

                    columns[key][row_index] = value

        order = {namespace: i for i, namespace in enumerate(namespaces)}
        keys = sorted(columns, key=lambda key: order[key[0]])  # Stable: keeps the column order in each namespace

        frame = pd.DataFrame({i: columns[key] for i, key in enumerate(keys)}, index=pd.RangeIndex(len(rows)))
        frame.columns = pd.MultiIndex.from_tuples(keys, names=COLUMN_LEVELS) if len(keys) > 0 else \
            pd.MultiIndex(levels=[[], []], codes=[[], []], names=COLUMN_LEVELS)
        frame.index.name = INDEX_NAME

        return frame

    @staticmethod
    def __frame_to_rows(frame: pd.DataFrame) -> List[LogRow]:
        """
            Convert the data frame into log rows. Missing cells are kept as *NaN*.

            :param frame: Data frame
            :return: Log rows
        """
        namespaces = list(dict.fromkeys(frame.columns.get_level_values(0)))
        rows = []

        for record in frame.to_dict("records"):
            row = {namespace: {} for namespace in namespaces}

            for (namespace, column), value in record.items():
                row[namespace][column] = value

            rows.append(row)

        return rows

    # ----------------------------------------------------------------------------------------------------------------
    # Logging
    # ----------------------------------------------------------------------------------------------------------------

    def append(self, row: LogRow):
        """
            Append a new log row.

            :param row: Log row
            :return: Nothing
        """
        rows = self.__rows()

        for namespace in row:
            self.__add_namespace(namespace)

        rows.append({namespace: values for namespace, values in row.items()})

    def update(self, row: LogRow, row_index: int = -1):
        """
            Update a log row. The missing rows are created.

            :param row: New log row
            :param row_index: Index of row, *default -1* (i.e., the last row)
            :return: Nothing
        """
        rows = self.__rows()

        for namespace in row:
            self.__add_namespace(namespace)

        if row_index == -1:
            row_index = max(0, len(rows) - 1)  # Last row

        while row_index >= len(rows):
            rows.append({})

        for namespace, values in row.items():
            rows[row_index].setdefault(namespace, {}).update(values)

    def __iter__(self) -> Iterator[Tuple[int, LogRow]]:
        """
            You can iterate over log rows index by index.

            :Example:
                Example for a loop in logs

                >>> for index, row in log:
                >>>     ...

            :return: Row index and log row
        """
        for row_index in range(len(self)):
            yield row_index, self[row_index]

    def __getitem__(self, key: Union[int, Tuple[int, str]]) -> Union[LogRow, Dict[str, Any]]:
        """
            This method provides the log row for *Row index*, or the values of a namespace for *(Row index, Namespace)*.
            The provided dictionaries are the stored ones, so changing them changes the log.

            :param key: Row index or (Row index, Namespace)
            :return: Log row or dictionary of the namespace
        """
        rows = self.__rows()

        if isinstance(key, int):
            row = rows[key]

            return {namespace: row.setdefault(namespace, {}) for namespace in self.namespaces}

        if key[1] not in self.namespaces:
            raise KeyError(key[1])

        return rows[key[0]].setdefault(key[1], {})

    def __setitem__(self, key: Union[int, Tuple[int, str], Tuple[int, str, str]],
                    value: Union[LogRow, Dict[str, Any], Any]):
        """
            This method updates the logs based on the given key:

            - *Row index*: Updates the log row with the given log row.
            - *(Row index, Namespace)*: Updates the row of the namespace with the given dictionary.
            - *(Row index, Namespace, Column)*: Sets the cell value.

            :param key: Row index, (Row index, Namespace) or (Row index, Namespace, Column)
            :param value: Log row, dictionary or cell value
            :return: Nothing
        """
        if isinstance(key, int):
            if not isinstance(value, dict):
                raise TypeError("If `key` is Integer, `value` must be LogRow")

            for namespace in value:
                self[key, namespace].update(value[namespace])
        elif isinstance(key, tuple) and len(key) == 2:
            if not isinstance(value, dict):
                raise TypeError("If `key` is (int, str), `value` must be Dict[str, Any]")

            self[key].update(value)
        elif isinstance(key, tuple) and len(key) == 3:
            self[key[0], key[1]][key[2]] = value
        else:
            raise TypeError("Unknown `key` Type.")

    def __len__(self) -> int:
        """
            This method provides the number of log rows.

            :return: The number of log rows
        """
        return len(self._rows) if self._rows is not None else len(self._frame)

    def __contains__(self, namespace: str) -> bool:
        """
            This method checks whether the namespace exists.

            :param namespace: Namespace
            :return: Whether the namespace exists
        """
        return namespace in self.namespaces

    # ----------------------------------------------------------------------------------------------------------------
    # Reading
    # ----------------------------------------------------------------------------------------------------------------

    def to_data_frame(self, namespace: Optional[str] = None) -> pd.DataFrame:
        """
            This method provides the logs as a data frame. The rows are the log rows (i.e., *RowIndex*).

            **Note**: A namespace without any column (e.g., not logged, or not saved into the file) provides a data
            frame without any column. Use *in* operator to check whether a namespace exists.

            :param namespace: Namespace. If it is None, whole table is provided with *(Namespace, Column)* columns.
            :return: Data frame
        """
        frame = self.__frame()

        if namespace is None:
            return frame

        if namespace not in frame.columns.get_level_values(0):  # Namespace without any column
            return pd.DataFrame(index=frame.index)

        return frame[namespace].rename_axis(columns=None)

    def merge(self, namespaces: Optional[List[str]] = None, separator: str = ".") -> pd.DataFrame:
        """
            This method merges the columns of the given namespaces into a single data frame row by row. The column
            names are *Namespace* + *separator* + *Column* (e.g., *Session.Round*). It is useful to combine the logs
            of the different namespaces (e.g., to generate a training data).

            :param namespaces: Namespaces in the given order, *default None* (i.e., all namespaces). The namespaces
                without any column are skipped.
            :param separator: Separator between the namespace and column names, *default "."*
            :return: Data frame
        """
        frame = self.__frame()

        if namespaces is None:
            namespaces = self.namespaces

        existing = set(frame.columns.get_level_values(0))
        columns = [(namespace, column) for namespace in namespaces if namespace in existing
                   for column in frame[namespace].columns]

        result = frame[columns] if len(columns) > 0 else pd.DataFrame(index=frame.index)
        result.columns = [f"{namespace}{separator}{column}" for namespace, column in columns]

        return result

    # ----------------------------------------------------------------------------------------------------------------
    # Saving & Loading
    # ----------------------------------------------------------------------------------------------------------------

    def save(self, file_path: str, log_format: LogFormat):
        """
            Save into the file in the given format. The namespaces without any column are not saved.

            - **Parquet**: Single table with *(Namespace, Column)* columns. It is the fastest one.
            - **CSV**: Single table whose first two header rows are the namespaces and the columns, separated by *","*.
            - **CSV-Semicolon**: Same as CSV, but separated by *";"*.
            - **Excel**: Each namespace is a separate sheet for the manual inspection.

            :param file_path: File path
            :param log_format: Log format
            :return: Nothing
        """
        log_extension(log_format)  # Validate the format

        frame = self.__serializable(self.__frame())

        if log_format == "Parquet":
            frame.to_parquet(file_path)  # RangeIndex is kept as metadata, which also restores the column levels
        elif log_format in CSV_SEPARATORS:
            if len(frame.columns) == 0:
                open(file_path, "w").close()
            else:
                frame.to_csv(file_path, index=False, sep=CSV_SEPARATORS[log_format])
        else:
            with pd.ExcelWriter(file_path) as writer:
                namespaces = list(dict.fromkeys(frame.columns.get_level_values(0)))

                if len(namespaces) == 0:  # Excel needs at least one sheet
                    pd.DataFrame().to_excel(writer, sheet_name=self.namespaces[0] if self.namespaces else "Log",
                                            index=False)

                for namespace in namespaces:
                    frame[namespace].to_excel(writer, sheet_name=namespace, index=False)

    @classmethod
    def load(cls, file_path: str, log_format: LogFormat, dtype: Optional[LogDtype] = None) -> "LogTable":
        """
            Load from the file in the given format. CSV and Excel do not keep the column types, so the types are
            inferred. The numerical texts with leading zeros (e.g., *"01"*) are kept as text.

            :param file_path: File path
            :param log_format: Log format
            :param dtype: Column types to force, *{Namespace: {Column: Type}}*, *default None*
            :return: LogTable
        """
        log_extension(log_format)  # Validate the format

        if log_format == "Parquet":
            frame = pd.read_parquet(file_path)
        elif log_format in CSV_SEPARATORS:
            try:
                frame = pd.read_csv(file_path, header=[0, 1], dtype=str, sep=CSV_SEPARATORS[log_format])
            except pd.errors.EmptyDataError:
                frame = pd.DataFrame()
        else:
            sheets = {namespace: sheet for namespace, sheet in
                      pd.read_excel(file_path, sheet_name=None, dtype=str).items() if len(sheet.columns) > 0}

            frame = pd.concat(sheets, axis=1) if len(sheets) > 0 else pd.DataFrame()

        if len(frame.columns) == 0:
            frame = cls.__rows_to_frame([{} for _ in range(len(frame))], [])

        frame.columns = pd.MultiIndex.from_tuples([tuple(column) for column in frame.columns], names=COLUMN_LEVELS)
        frame.index = pd.RangeIndex(len(frame), name=INDEX_NAME)

        forced = {(namespace, column): column_type for namespace, columns in (dtype or {}).items()
                  for column, column_type in columns.items()}

        for key in frame.columns:
            if key in forced:
                frame[key] = frame[key].map(lambda value: value if _is_missing(value) else forced[key](value))
            elif log_format != "Parquet":  # Parquet keeps the types
                frame[key] = cls.__infer_type(frame[key])

        log = cls(dict.fromkeys(frame.columns.get_level_values(0)))
        log._rows = None
        log._frame = frame

        return log

    @staticmethod
    def __serializable(frame: pd.DataFrame) -> pd.DataFrame:
        """
            Convert the cells which cannot be written as they are (e.g., *Bid* objects, or texts and numbers in the
            same column) into texts.

            :param frame: Data frame
            :return: Writable data frame
        """
        converted = {}

        for column in frame.columns:
            if frame[column].dtype != object:
                continue

            kinds = set()

            for value in frame[column]:
                if _is_missing(value):
                    continue
                elif isinstance(value, (bool, np.bool_)):
                    kinds.add(bool)
                elif isinstance(value, (int, float, np.integer, np.floating)):
                    kinds.add(float)
                elif isinstance(value, str):
                    kinds.add(str)
                else:
                    kinds.add(object)

            if len(kinds) > 1 or object in kinds:
                converted[column] = frame[column].map(lambda value: value if _is_missing(value) else str(value))

        if len(converted) == 0:
            return frame

        frame = frame.copy()

        for column, values in converted.items():
            frame[column] = values.astype(object)

        return frame

    @staticmethod
    def __infer_type(column: pd.Series) -> pd.Series:
        """
            Infer the type of the column read as text.

            :param column: Text column
            :return: Typed column
        """
        values = column.dropna()

        if len(values) == 0:
            return column.astype(float)

        if values.isin(["True", "False"]).all():
            return column.map(lambda value: value if _is_missing(value) else value == "True")

        if values.str.match(r"^\s*[+-]?0\d").any():  # Leading zeros: keep as text (e.g., domain name "01")
            return column

        numbers = pd.to_numeric(values, errors="coerce")

        if numbers.notna().all():
            return pd.to_numeric(column)

        return column
