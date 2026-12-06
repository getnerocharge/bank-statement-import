# Copyright 2013-2016 Therp BV <https://therp.nl>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
import logging
import zipfile
from io import BytesIO

from odoo import models

_logger = logging.getLogger(__name__)


class AccountStatementImport(models.TransientModel):
    _inherit = "account.statement.import"

    def _parse_file(self, data_file):
        """Parse a CAMT053 XML file."""
        try:
            parser = self.env["account.statement.import.camt.parser"]
            _logger.debug("Try parsing with camt.")
            currency, account_number, statements = parser.parse(data_file)
            self._camt_set_unique_import_id(statements)
            return currency, account_number, statements
        except ValueError:
            try:
                with zipfile.ZipFile(BytesIO(data_file)) as data:
                    currency = None
                    account_number = None
                    transactions = []
                    for member in data.namelist():
                        currency, account_number, new = self._parse_file(
                            data.open(member).read()
                        )
                        transactions.extend(new)
                return currency, account_number, transactions
            # pylint: disable=except-pass
            except (zipfile.BadZipFile, ValueError):
                _logger.exception("BadZipfile exception")
            # Not a camt file, returning super will call next candidate:
            _logger.debug("Statement file was not a camt file.", exc_info=True)
        return super()._parse_file(data_file)

    def _camt_set_unique_import_id(self, statements):
        """Give every transaction an id built from the statement id and its position.

        account_statement_import_file skips a transaction whose unique_import_id
        exists already, and refuses a file of which every transaction was imported
        before. Without an id, importing the same file twice creates every line
        twice. The statement id (Stmt/Id) is unique per account at the bank.
        """
        for statement in statements:
            name = statement.get("name")
            if not name:
                continue
            for sequence, transaction in enumerate(statement["transactions"], 1):
                transaction.setdefault("unique_import_id", f"{name}-{sequence}")
