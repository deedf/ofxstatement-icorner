"""ofxstatement plugin for XLS files dowloaded from icorner.ch"""

from datetime import datetime
from decimal import Decimal
from typing import cast
import xlrd

from ofxstatement.parser import StatementParser
from ofxstatement.plugin import Plugin
from ofxstatement.statement import (
    Statement,
    StatementLine,
    generate_transaction_id,
)


class ICornerStatementParser(StatementParser):
    """Parser for XLS files downloaded from icorner.ch"""

    header = [
        "Date",
        "Description",
        "Card",
        "Currency",
        "Amount",
        "Status",
    ]

    def __init__(self, filename):
        """Create a new ICornerStatementParser instance."""

        super().__init__()
        self.col_index = dict(zip(self.header, range(0, 5)))

        self.workbook = xlrd.open_workbook(filename=filename)
        self.sheet = self.workbook.sheet_by_index(0)
        self.sheet.tidy_dimensions()
        self.validate()
        self.statement.currency = self.sheet.cell_value(1, self.col_index["Currency"])
        self.statement.account_id = self.sheet.cell_value(1, self.col_index["Card"])

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.workbook.release_resources()

    def validate(self):
        """
        Naive validation to make sure that the XLSX document is structured
        the way it was when this parser was written.

        :raises ValueError if workbook has invalid format
        """

        try:
            assert self.header == self.sheet.row_values(0)
        except AssertionError as e:
            raise ValueError(e) from e

    def split_records(self):
        # Skip the header
        for row_index in range(1, self.sheet.nrows):
            row = self.sheet.row(row_index)
            yield [c.value for c in row]

    def parse(self) -> Statement:
        """Read and parse statement

        Return Statement object

        May raise exceptions.ParseException on malformed input.
        """
        statement = super().parse()
        # Set the start and end dates of the statement based on the transactions
        if statement.lines:
            statement.start_date = min(
                cast(datetime, line.date) for line in statement.lines
            )
            statement.end_date = max(
                cast(datetime, line.date) for line in statement.lines
            )
        return statement

    def parse_record(self, line):
        stmt_line = StatementLine()

        stmt_line.date = datetime.strptime(line[self.col_index["Date"]], "%d/%m/%Y")
        stmt_line.memo = line[self.col_index["Description"]]
        if line[self.col_index["Currency"]] != self.statement.currency:
            raise ValueError(f"Unexpected currency: {line[self.col_index['Currency']]}")
        if (
            line[self.col_index["Card"]]
            and line[self.col_index["Card"]] != self.statement.account_id
        ):
            raise ValueError(f"Unexpected account ID: {line[self.col_index['Card']]}")
        statement_amount = Decimal(line[self.col_index["Amount"]])
        if line[self.col_index["Card"]]:
            stmt_line.trntype = "POS"
            stmt_line.amount = -statement_amount
        elif statement_amount < 0:
            stmt_line.trntype = "PAYMENT"
            stmt_line.amount = -statement_amount
        else:
            stmt_line.trntype = "FEE"
            stmt_line.amount = statement_amount
        stmt_line.id = generate_transaction_id(stmt_line)
        return stmt_line


class ICornerPlugin(Plugin):
    """parses the ``transactions.xls`` file exported from the Swiss Cornèr bank
    on their icorner.ch website."""

    def get_parser(self, filename):
        return ICornerStatementParser(filename)
