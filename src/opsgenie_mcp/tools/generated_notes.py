"""Vendor settings read by generated.py (see _hook): what each change tool does and whether it can be undone."""

# Tools whose answer holds keys or settings that include secrets; only these return them, unfiltered.
SECRET_TOOLS = frozenset(("opsgenie_create_integration", "opsgenie_get_integration"))

EFFECTS = {'opsgenie_add_details': 'Adds to the record; the addition can be removed again.',
 'opsgenie_add_team_member': 'Adds to the record; the addition can be removed again.',
 'opsgenie_authenticate_integration': 'Sends credentials to the vendor to check an integration of the given type; '
                                      'creates nothing.',
 'opsgenie_cancel_maintenance': 'Cancels it. It cannot be reopened; create a new one.',
 'opsgenie_change_alert_policy_order': 'Changes the execution order, which changes which one acts first; set the order '
                                       'back to undo.',
 'opsgenie_change_notification_rule_order': 'Changes the execution order, which changes which one acts first; set the '
                                            'order back to undo.',
 'opsgenie_change_policy_order': 'Changes the execution order, which changes which one acts first; set the order back '
                                 'to undo.',
 'opsgenie_change_team_routing_rule_order': 'Changes the execution order, which changes which one acts first; set the '
                                            'order back to undo.',
 'opsgenie_close_incident': 'Closes it. It can be reopened only in the Opsgenie console.',
 'opsgenie_create_alert_policy': 'Creates a new record; delete it to undo.',
 'opsgenie_create_contact': 'Creates a new record; delete it to undo.',
 'opsgenie_create_custom_user_role': 'Creates a new record; delete it to undo.',
 'opsgenie_create_escalation': 'Creates a new record; delete it to undo.',
 'opsgenie_create_forwarding_rule': 'Creates a new record; delete it to undo.',
 'opsgenie_create_heartbeat': 'Creates a new record; delete it to undo.',
 'opsgenie_create_incident': 'Creates a new record; delete it to undo.',
 'opsgenie_create_integration': "Creates an integration; delete it to undo. The answer carries the integration's keys "
                                'and settings.',
 'opsgenie_create_integration_action': 'Creates a new record; delete it to undo.',
 'opsgenie_create_maintenance': 'Creates a new record; delete it to undo.',
 'opsgenie_create_notification_rule': 'Creates a new record; delete it to undo.',
 'opsgenie_create_notification_rule_step': 'Creates a new record; delete it to undo.',
 'opsgenie_create_policy': 'Creates a new record; delete it to undo.',
 'opsgenie_create_saved_searches': 'Creates a new record; delete it to undo.',
 'opsgenie_create_schedule': 'Creates a new record; delete it to undo.',
 'opsgenie_create_schedule_override': 'Creates a new record; delete it to undo.',
 'opsgenie_create_schedule_rotation': 'Creates a new record; delete it to undo.',
 'opsgenie_create_team': 'Creates a new record; delete it to undo.',
 'opsgenie_create_team_role': 'Creates a new record; delete it to undo.',
 'opsgenie_create_team_routing_rule': 'Creates a new record; delete it to undo.',
 'opsgenie_create_user': 'Creates a new record; delete it to undo.',
 'opsgenie_delete_alert_policy': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                 'created again.',
 'opsgenie_delete_contact': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                            'again.',
 'opsgenie_delete_custom_user_role': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                     'created again.',
 'opsgenie_delete_escalation': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                               'again.',
 'opsgenie_delete_forwarding_rule': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                    'created again.',
 'opsgenie_delete_heartbeat': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                              'again.',
 'opsgenie_delete_incident': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                             'again.',
 'opsgenie_delete_integration': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                'created again.',
 'opsgenie_delete_maintenance': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                'created again.',
 'opsgenie_delete_notification_rule': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                      'created again.',
 'opsgenie_delete_notification_rule_step': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it '
                                           'must be created again.',
 'opsgenie_delete_policy': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                           'again.',
 'opsgenie_delete_saved_search': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                 'created again.',
 'opsgenie_delete_schedule': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                             'again.',
 'opsgenie_delete_schedule_override': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                      'created again.',
 'opsgenie_delete_schedule_rotation': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                      'created again.',
 'opsgenie_delete_team': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                         'again.',
 'opsgenie_delete_team_member': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                'created again.',
 'opsgenie_delete_team_role': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                              'again.',
 'opsgenie_delete_team_routing_rule': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be '
                                      'created again.',
 'opsgenie_delete_user': 'Deletes it. Opsgenie keeps no copy: the delete cannot be undone and it must be created '
                         'again.',
 'opsgenie_disable_alert_policy': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_disable_contact': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_disable_heartbeat': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_disable_integration': 'Switches the integration off (it stops processing events); enable it to undo.',
 'opsgenie_disable_notification_rule': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_disable_notification_rule_step': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_disable_policy': 'Switches it disabled; use the enable tool to undo.',
 'opsgenie_enable_alert_policy': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_enable_contact': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_enable_heartbeat': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_enable_integration': 'Switches the integration on; disable it to undo.',
 'opsgenie_enable_notification_rule': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_enable_notification_rule_step': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_enable_policy': 'Switches it enabled; use the disable tool to undo.',
 'opsgenie_execute_custom_alert_action': 'Runs the named custom action on the alert, which can trigger the outgoing '
                                         'integrations configured for it. Cannot be undone.',
 'opsgenie_ping': "Records a heartbeat ping (changes the heartbeat's last-seen time; sent as GET). Not undoable, "
                  'harmless to repeat.',
 'opsgenie_remove_attachment': 'Removes it from the alert. The removal cannot be undone.',
 'opsgenie_remove_details': 'Removes it from the alert. The removal cannot be undone.',
 'opsgenie_update_alert_description': 'Overwrites the given fields; the previous values are not kept, so note them '
                                      'first to undo.',
 'opsgenie_update_alert_message': 'Overwrites the given fields; the previous values are not kept, so note them first '
                                  'to undo.',
 'opsgenie_update_alert_policy': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                                 'undo.',
 'opsgenie_update_contact': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                            'undo.',
 'opsgenie_update_custom_user_role': 'Overwrites the given fields; the previous values are not kept, so note them '
                                     'first to undo.',
 'opsgenie_update_escalation': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                               'undo.',
 'opsgenie_update_forwarding_rule': 'Overwrites the given fields; the previous values are not kept, so note them first '
                                    'to undo.',
 'opsgenie_update_heartbeat': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                              'undo.',
 'opsgenie_update_integration': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                                'undo.',
 'opsgenie_update_integration_actions': 'Overwrites the given fields; the previous values are not kept, so note them '
                                        'first to undo.',
 'opsgenie_update_maintenance': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                                'undo.',
 'opsgenie_update_notification_rule': 'Overwrites the given fields; the previous values are not kept, so note them '
                                      'first to undo.',
 'opsgenie_update_notification_rule_step': 'Overwrites the given fields; the previous values are not kept, so note '
                                           'them first to undo.',
 'opsgenie_update_policy': 'Overwrites the given fields; the previous values are not kept, so note them first to undo.',
 'opsgenie_update_saved_search': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                                 'undo.',
 'opsgenie_update_schedule': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                             'undo.',
 'opsgenie_update_schedule_override': 'Overwrites the given fields; the previous values are not kept, so note them '
                                      'first to undo.',
 'opsgenie_update_schedule_rotation': 'Overwrites the given fields; the previous values are not kept, so note them '
                                      'first to undo.',
 'opsgenie_update_team': 'Overwrites the given fields; the previous values are not kept, so note them first to undo.',
 'opsgenie_update_team_role': 'Overwrites the given fields; the previous values are not kept, so note them first to '
                              'undo.',
 'opsgenie_update_team_routing_rule': 'Overwrites the given fields; the previous values are not kept, so note them '
                                      'first to undo.',
 'opsgenie_update_user': 'Overwrites the given fields; the previous values are not kept, so note them first to undo.'}

# The calendar export is raw text (.ics) that no field filter can clean, and it names the people on call.
EXCLUDED = {
    "opsgenie_export_schedule": "returns raw calendar text that can contain participant e-mail addresses",
    "opsgenie_export_on_call_user": "returns raw calendar text that can contain participant e-mail addresses",
}
