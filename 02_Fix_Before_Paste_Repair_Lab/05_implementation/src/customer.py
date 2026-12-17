class Customer:
    """
    A private customer (T4 decision 22). Store devices have no customer.

    Two fields only:
    - intake_patience_minutes: 20 for a regular device, 14 for an urgent one,
      set by PrivateArrivalEvent when it creates the customer.
    - current_visit_token: number of the current pickup visit. A patience
      expiry that belongs to an older visit carries an old token and is
      ignored, so a stale event cannot affect a new visit.
    """

    def __init__(self, intake_patience_minutes):
        self.intake_patience_minutes = intake_patience_minutes
        self.current_visit_token = 0

    def start_new_pickup_visit(self):
        """Begin a new pickup visit and return its token."""
        self.current_visit_token += 1
        return self.current_visit_token

    def is_current_visit(self, visit_token):
        """True if the token belongs to the current visit."""
        return visit_token == self.current_visit_token

    def __repr__(self):
        return (f"Customer(patience={self.intake_patience_minutes}, "
                f"visit={self.current_visit_token})")
