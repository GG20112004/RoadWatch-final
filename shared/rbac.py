"""Role based permissions for the RoadWatch dashboard."""

ACTIONS = (
    'view_live', 'view_alerts', 'view_demo', 'acknowledge_alert', 'anchor_evidence',
    'verify_evidence', 'init_ledger', 'view_access_log', 'verify_log', 'manage_users',
)

PERMISSIONS = {
    'viewer': frozenset({'view_live', 'view_alerts', 'view_demo'}),
    'operator': frozenset({'view_live', 'view_alerts', 'view_demo', 'acknowledge_alert',
                           'anchor_evidence', 'verify_evidence'}),
    'auditor': frozenset({'view_live', 'view_alerts', 'view_demo', 'verify_evidence',
                          'view_access_log', 'verify_log'}),
    'admin': frozenset(ACTIONS),
}

ROLES = tuple(PERMISSIONS)


def can(role, action):
    """Return whether a role may perform an action. Unknown values are denied."""
    if not isinstance(role, str) or not isinstance(action, str):
        return False
    return action in PERMISSIONS.get(role, ())
