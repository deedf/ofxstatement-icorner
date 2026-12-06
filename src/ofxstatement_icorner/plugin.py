# -*- coding: utf-8 -*-
from datetime import datetime
from decimal import Decimal
import xlrd

from ofxstatement.parser import StatementParser
from ofxstatement.plugin import Plugin
from ofxstatement.statement import (
    Currency,
    Statement,
    StatementLine,
    generate_transaction_id,
)


class ICornerStatementParser(StatementParser):
    header = [
        "Date",
        "Description",
        "Card",
        "Currency",
        "Amount",
        "Status",
    ]

    def __init__(self, fin):
        """Create a new ICornerStatementParser instance."""

        self.col_index = dict(zip(self.header, range(0, 11)))

        self.workbook = xlrd.open_workbook(filename=fin)
        self.sheet = self.workbook.sheet_by_index(0)
        # dimensions are incorrectly set in the XLSX-file
        self.sheet.tidy_dimensions()

        self.validate()

        self.statement = self.parse_statement()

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

    def parse_statement(self):
        statement = Statement()

        return statement

    def split_records(self):
        # Skip the header
        for row_index in range(1, self.sheet.nrows):
            row = self.sheet.row(row_index)
            yield [c.value for c in row]

    def parse_record(self, row):
        stmt_line = StatementLine()

        stmt_line.date = datetime.strptime(row[self.col_index["Date"]], "%d/%m/%Y")
        stmt_line.memo = row[self.col_index["Description"]]
        stmt_line.currency = Currency(row[self.col_index["Currency"]])
        statement_amount = Decimal(row[self.col_index["Amount"]])
        if row[self.col_index["Card"]]:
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
    """parses the ``transactions.xls`` file exported from the Swiss Cornèr bank on their icorner.ch website."""

    def get_parser(self, fin):
        return ICornerStatementParser(fin)
