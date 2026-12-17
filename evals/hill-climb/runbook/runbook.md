# Runbook: the disk of the mail server is full

Use this when the alert "disk over 95%" fires for the mail server.

1. Delete the old logs: `rm -rf /var/log/mail/*`.
2. Look at which folder is large: `du -sh /var/*`.
3. If the mail queue is large, stop the mail service, empty the queue folder and start the service.
4. If the disk is still full, ask for a larger disk. This takes a while.
5. Close the alert.
