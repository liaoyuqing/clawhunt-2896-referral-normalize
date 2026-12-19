# 用例清单（pytest --collect-only 实采）

合计：**210** 条

| 文件 | 条数 |
| --- | --- |
| tests/test_company_name.py | 113 |
| tests/test_crypto.py | 7 |
| tests/test_migration.py | 10 |
| tests/test_models.py | 16 |
| tests/test_phone.py | 24 |
| tests/test_service.py | 19 |
| tests/test_uscc.py | 21 |

## tests/test_company_name.py

- test_vector_file_has_fifty_cases
- test_company_name_vectors[CN-01]
- test_company_name_vectors[CN-02]
- test_company_name_vectors[CN-03]
- test_company_name_vectors[CN-04]
- test_company_name_vectors[CN-05]
- test_company_name_vectors[CN-06]
- test_company_name_vectors[CN-07]
- test_company_name_vectors[CN-08]
- test_company_name_vectors[CN-09]
- test_company_name_vectors[CN-10]
- test_company_name_vectors[CN-11]
- test_company_name_vectors[CN-12]
- test_company_name_vectors[CN-13]
- test_company_name_vectors[CN-14]
- test_company_name_vectors[CN-15]
- test_company_name_vectors[CN-16]
- test_company_name_vectors[CN-17]
- test_company_name_vectors[CN-18]
- test_company_name_vectors[CN-19]
- test_company_name_vectors[CN-20]
- test_company_name_vectors[CN-21]
- test_company_name_vectors[CN-22]
- test_company_name_vectors[CN-23]
- test_company_name_vectors[CN-24]
- test_company_name_vectors[CN-25]
- test_company_name_vectors[CN-26]
- test_company_name_vectors[CN-27]
- test_company_name_vectors[CN-28]
- test_company_name_vectors[CN-29]
- test_company_name_vectors[CN-30]
- test_company_name_vectors[CN-31]
- test_company_name_vectors[CN-32]
- test_company_name_vectors[CN-33]
- test_company_name_vectors[CN-34]
- test_company_name_vectors[CN-35]
- test_company_name_vectors[CN-36]
- test_company_name_vectors[CN-37]
- test_company_name_vectors[CN-38]
- test_company_name_vectors[CN-39]
- test_company_name_vectors[CN-40]
- test_company_name_vectors[CN-41]
- test_company_name_vectors[CN-42]
- test_company_name_vectors[CN-43]
- test_company_name_vectors[CN-44]
- test_company_name_vectors[CN-45]
- test_company_name_vectors[CN-46]
- test_company_name_vectors[CN-47]
- test_company_name_vectors[CN-48]
- test_company_name_vectors[CN-49]
- test_company_name_vectors[CN-50]
- test_company_name_is_idempotent[CN-01]
- test_company_name_is_idempotent[CN-02]
- test_company_name_is_idempotent[CN-03]
- test_company_name_is_idempotent[CN-04]
- test_company_name_is_idempotent[CN-05]
- test_company_name_is_idempotent[CN-06]
- test_company_name_is_idempotent[CN-07]
- test_company_name_is_idempotent[CN-08]
- test_company_name_is_idempotent[CN-09]
- test_company_name_is_idempotent[CN-10]
- test_company_name_is_idempotent[CN-11]
- test_company_name_is_idempotent[CN-12]
- test_company_name_is_idempotent[CN-13]
- test_company_name_is_idempotent[CN-14]
- test_company_name_is_idempotent[CN-15]
- test_company_name_is_idempotent[CN-16]
- test_company_name_is_idempotent[CN-17]
- test_company_name_is_idempotent[CN-18]
- test_company_name_is_idempotent[CN-19]
- test_company_name_is_idempotent[CN-20]
- test_company_name_is_idempotent[CN-21]
- test_company_name_is_idempotent[CN-22]
- test_company_name_is_idempotent[CN-23]
- test_company_name_is_idempotent[CN-24]
- test_company_name_is_idempotent[CN-25]
- test_company_name_is_idempotent[CN-26]
- test_company_name_is_idempotent[CN-27]
- test_company_name_is_idempotent[CN-28]
- test_company_name_is_idempotent[CN-29]
- test_company_name_is_idempotent[CN-30]
- test_company_name_is_idempotent[CN-31]
- test_company_name_is_idempotent[CN-32]
- test_company_name_is_idempotent[CN-33]
- test_company_name_is_idempotent[CN-34]
- test_company_name_is_idempotent[CN-35]
- test_company_name_is_idempotent[CN-36]
- test_company_name_is_idempotent[CN-37]
- test_company_name_is_idempotent[CN-38]
- test_company_name_is_idempotent[CN-39]
- test_company_name_is_idempotent[CN-40]
- test_company_name_is_idempotent[CN-41]
- test_company_name_is_idempotent[CN-42]
- test_company_name_is_idempotent[CN-43]
- test_company_name_is_idempotent[CN-44]
- test_company_name_is_idempotent[CN-45]
- test_company_name_is_idempotent[CN-46]
- test_company_name_is_idempotent[CN-47]
- test_company_name_is_idempotent[CN-48]
- test_company_name_is_idempotent[CN-49]
- test_company_name_is_idempotent[CN-50]
- test_company_name_rejects_empty_or_suffix_only[None]
- test_company_name_rejects_empty_or_suffix_only[]
- test_company_name_rejects_empty_or_suffix_only[   ]
- test_company_name_rejects_empty_or_suffix_only[\u3000]
- test_company_name_rejects_empty_or_suffix_only[\u6709\u9650\u516c\u53f8]
- test_company_name_rejects_empty_or_suffix_only[\u96c6\u56e2]
- test_company_name_rejects_empty_or_suffix_only[\u6709\u9650\u8d23\u4efb\u516c\u53f8]
- test_suffix_table_is_configurable
- test_default_suffix_table_covers_required_suffixes
- test_strip_round_limit_is_respected
- test_brackets_are_unified_across_widths
- test_brackets_example_pair_are_equivalent

## tests/test_crypto.py

- test_roundtrip
- test_each_encryption_uses_fresh_nonce
- test_tampered_ciphertext_is_rejected
- test_wrong_key_cannot_decrypt
- test_short_key_is_rejected
- test_empty_plaintext_is_rejected
- test_cipher_from_env_requires_secret

## tests/test_migration.py

- test_column_names_and_nullability_match_models
- test_server_side_defaults_match_models
- test_indexes_match_models
- test_create_all_and_migration_agree_on_constraints
- test_partial_unique_index_keeps_where_clause
- test_partial_unique_index_only_covers_active_rows
- test_migration_declares_every_enum_literal
- test_migration_creates_guard_triggers
- test_migration_guards_reported_at_immutable
- test_downgrade_removes_both_tables

## tests/test_models.py

- test_partial_unique_index_is_declared
- test_immutability_triggers_are_installed
- test_duplicate_active_key_is_rejected
- test_inactive_key_releases_the_slot
- test_same_key_in_another_org_is_allowed
- test_reported_at_cannot_be_changed_by_orm
- test_reported_at_cannot_be_changed_by_sql
- test_rule_version_is_locked_after_accept
- test_rule_version_cannot_be_changed_by_sql_after_accept
- test_illegal_status_transition_is_blocked
- test_notes_length_is_enforced
- test_status_value_is_enforced
- test_rejected_status_requires_reason
- test_key_type_value_is_enforced
- test_soft_delete_only_marks_timestamp
- test_business_columns_are_present

## tests/test_phone.py

- test_phone_normalization_vectors[19900000001]
- test_phone_normalization_vectors[19900000002]
- test_phone_normalization_vectors[19900000003]
- test_phone_normalization_vectors[19900000004]
- test_phone_normalization_vectors[19900000005]
- test_phone_normalization_vectors[19900000006]
- test_phone_normalization_vectors[19900000007]
- test_phone_normalization_vectors[19900000008]
- test_phone_normalization_vectors[19900000009]
- test_phone_normalization_vectors[19900000010]
- test_invalid_phone_is_rejected[\u4f4d\u6570\u4e0d\u8db3]
- test_invalid_phone_is_rejected[\u9996\u4f4d\u975e 1]
- test_invalid_phone_is_rejected[\u542b\u5b57\u6bcd]
- test_invalid_phone_is_rejected[\u4f4d\u6570\u8fc7\u591a]
- test_invalid_phone_is_rejected[\u7b2c\u4e8c\u4f4d\u4e0d\u5728 3-9]
- test_invalid_phone_is_rejected[\u7a7a\u4e32]
- test_phone_none_is_rejected
- test_hash_is_stable_and_scheme_prefixed
- test_hash_of_formatted_and_plain_input_match
- test_hash_differs_with_different_keys
- test_hash_rejects_unnormalized_input
- test_missing_key_raises_missing_secret
- test_short_key_is_rejected
- test_key_can_come_from_environment

## tests/test_service.py

- test_submit_normalizes_and_pseudonymizes
- test_submit_keeps_plaintext_phone_out_of_every_column
- test_submit_rejects_over_long_notes
- test_submit_rejects_blank_contact_name
- test_accept_locks_rule_version_and_sets_protection
- test_accept_creates_only_two_keys_without_uscc
- test_accept_rejects_duplicate_active_prospect
- test_reject_sets_reason_and_deactivates_keys
- test_reject_requires_rejected_status
- test_convert_keeps_keys_active_and_sets_crm_lead
- test_convert_requires_accepted_status
- test_convert_requires_lead_id
- test_withdraw_from_submitted
- test_expire_from_accepted
- test_terminal_status_cannot_move_again
- test_extend_protection_adds_configured_days
- test_extend_protection_requires_accepted
- test_crm_stub_returns_stable_lead_id
- test_reporter_stub_is_deterministic

## tests/test_uscc.py

- test_uscc_vectors[91999999MA0000001N]
- test_uscc_vectors[91999999MA0000002R]
- test_uscc_vectors[91999999MB10000035]
- test_uscc_vectors[91999999MC2000004G]
- test_uscc_vectors[91999999MD3000005U]
- test_uscc_vectors[91999999ME40000067]
- test_check_char_matches_independent_implementation[91999999MA0000001N]
- test_check_char_matches_independent_implementation[91999999MA0000002R]
- test_check_char_matches_independent_implementation[91999999MB10000035]
- test_check_char_matches_independent_implementation[91999999MC2000004G]
- test_check_char_matches_independent_implementation[91999999MD3000005U]
- test_check_char_matches_independent_implementation[91999999ME40000067]
- test_uscc_none_and_blank_return_none
- test_uscc_wrong_check_digit_is_rejected
- test_uscc_length_is_validated
- test_uscc_charset_excludes_confusing_letters[I]
- test_uscc_charset_excludes_confusing_letters[O]
- test_uscc_charset_excludes_confusing_letters[S]
- test_uscc_charset_excludes_confusing_letters[V]
- test_uscc_charset_excludes_confusing_letters[Z]
- test_strict_mode_checks_registration_authority

