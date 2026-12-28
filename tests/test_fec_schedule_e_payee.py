"""Schedule E downloads keep the vendor (payee) side of each independent expenditure."""

from __future__ import annotations

import pandas as pd

import scripts.download_fec_committees as committees
import scripts.download_fec_schedule_e_resumable as resumable

_ORIGINAL = [
    "cycle",
    "committee_id",
    "committee_name",
    "candidate_id",
    "candidate_name",
    "support_oppose_indicator",
    "expenditure_amount",
    "expenditure_date",
    "office",
    "office_state",
    "office_district",
    "category_code_full",
]


def _item(**overrides):
    item = {
        "committee_id": "C00000001",
        "committee_name": "PR FUTURE PAC",
        "candidate_id": "H0PR00001",
        "candidate_name": "DOE, JANE",
        "support_oppose_indicator": "S",
        "expenditure_amount": 1500.0,
        "expenditure_date": "2024-05-01",
        "payee_name": "ISLA MEDIA LLC",
        "payee_city": "SAN JUAN",
        "payee_state": "PR",
        "payee_zip": "00901",
        "expenditure_description": "TV AD PRODUCTION",
        "transaction_id": "SE.1",
        "sub_id": "4051520241234567",
        "image_number": "202405019876",
        "memo_code": None,
        "is_notice": False,
    }
    item.update(overrides)
    return item


def test_both_downloaders_share_one_column_list_with_the_old_columns_first():
    assert committees.INDEPENDENT_EXPENDITURE_COLUMNS[: len(_ORIGINAL)] == _ORIGINAL
    assert resumable.COLUMNS == committees.INDEPENDENT_EXPENDITURE_COLUMNS
    assert committees.INDEPENDENT_EXPENDITURE_COLUMNS[len(_ORIGINAL) :] == (
        committees.SCHEDULE_E_PAYEE_FIELDS
    )


def test_normalize_rows_keeps_the_payee():
    (row,) = resumable.normalize_rows([_item()], 2024)
    assert row["payee_name"] == "ISLA MEDIA LLC"
    assert row["payee_state"] == "PR"
    assert row["expenditure_description"] == "TV AD PRODUCTION"
    assert row["sub_id"] == "4051520241234567"
    assert row["memo_code"] == ""  # a null memo_code is blank, not "None"
    assert row["is_notice"] is False
    assert list(row) == resumable.COLUMNS


def test_a_missing_payee_is_blank_not_invented():
    item = _item()
    for field in committees.SCHEDULE_E_PAYEE_FIELDS:
        item.pop(field)
    (row,) = resumable.normalize_rows([item], 2024)
    assert all(row[field] == "" for field in committees.SCHEDULE_E_PAYEE_FIELDS)


def test_checkpoints_written_before_the_payee_columns_still_assemble(tmp_path):
    checkpoints = tmp_path / "checkpoints"
    old_page = resumable.page_path(checkpoints, 2024, 0, 1)
    old_page.parent.mkdir(parents=True)
    pd.DataFrame([{c: "x" for c in _ORIGINAL}], columns=_ORIGINAL).to_csv(old_page, index=False)
    new_page = resumable.page_path(checkpoints, 2024, 0, 2)
    pd.DataFrame(resumable.normalize_rows([_item()], 2024), columns=resumable.COLUMNS).to_csv(
        new_page, index=False
    )

    frame = resumable.assemble_output(checkpoints, tmp_path / "out.csv")

    assert list(frame.columns) == resumable.COLUMNS
    assert len(frame) == 2
    old = frame[frame["committee_id"] == "x"].iloc[0]
    assert all(pd.isna(old[f]) or old[f] == "" for f in committees.SCHEDULE_E_PAYEE_FIELDS)
    assert set(frame["payee_name"].dropna()) >= {"ISLA MEDIA LLC"}


def test_two_lines_that_differ_only_by_transaction_are_both_kept(tmp_path):
    # Before the identifiers were captured, two same-day, same-amount lines to the same
    # candidate collapsed into one in assemble_output's drop_duplicates.
    checkpoints = tmp_path / "checkpoints"
    page = resumable.page_path(checkpoints, 2024, 0, 1)
    page.parent.mkdir(parents=True)
    rows = resumable.normalize_rows(
        [_item(sub_id="1", transaction_id="SE.1"), _item(sub_id="2", transaction_id="SE.2")], 2024
    )
    pd.DataFrame(rows, columns=resumable.COLUMNS).to_csv(page, index=False)

    assert len(resumable.assemble_output(checkpoints, tmp_path / "out.csv")) == 2
