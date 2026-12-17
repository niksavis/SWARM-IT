# Plan: move the orders database to the new server

Goal: move the `orders` database (180 GB) to the new server during the window on Sunday, 02:00 to 04:00. No order may be lost. The shop may be read-only during the window.

Facts: the copy over the network runs at 25 MB per second (measured). The backup tool takes 30 minutes for a full backup (measured). The shop writes about 3 orders per minute at night.

## Steps

1. 01:30: check that the new server runs the same database version as the old one. Stop and postpone when it does not.
2. 02:00: copy the database files from the old server to the new server with the network copy.
3. After the copy: switch the shop to read-only, so that no new order arrives.
4. Compare the row count of each table on both servers.
5. Point the shop to the new server by changing the DNS name `orders-db`. The time to live of the name is 24 hours. The shop resolves the name for each new connection.
6. Switch the shop back to read-write and place one test order.
7. 04:00: delete the database on the old server to free the disk.
8. Monday: take the first full backup of the new server.

## If something goes wrong

Point `orders-db` back to the old server and switch the shop to read-write. The old server still has all the data, so this is safe at any time, also on Monday.

## Not in this plan

The report server reads from a nightly export and does not connect to `orders-db`. It needs no change.
