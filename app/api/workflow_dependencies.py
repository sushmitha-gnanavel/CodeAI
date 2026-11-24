
def get_current_owner_id() -> str:
    """
    Temporary local-development identity.

    Replace this function with the authenticated company user's
    identity before deploying the workflow API publicly.

    Never accept owner_id directly from an API request.
    """
    return "local-development"
