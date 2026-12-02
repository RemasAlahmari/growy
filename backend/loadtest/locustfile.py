"""Student 4 - load test (LT). Many fake users open the app at the same time.

Each fake user, again and again: opens Home or Groups, then waits 1-3 seconds.
It only READS data, so it never uses Gemini and never changes anything.

Install once:   pip install locust requests
Run (from the backend folder), one line per test:
  LT-01:  locust -f loadtest/locustfile.py --host https://growy-api.onrender.com -u 10 -r 5 -t 2m --headless --csv results/lt01
  LT-02:  ... same with  -u 25  and  --csv results/lt02
  LT-03:  ... same with  -u 50  and  --csv results/lt03
(-u = number of users, -r = new users per second, -t = how long)
"""
import os

from locust import HttpUser, between, task


class GrowyUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        # Every request is sent with the test account's login token.
        self.client.headers["Authorization"] = "Bearer " + os.environ["GROWY_TEST_TOKEN"]

    @task(3)  # Home is opened 3 times more often than Groups
    def open_home(self):
        self.client.get("/users/me")
        self.client.get("/habits/today")

    @task(1)
    def open_groups(self):
        self.client.get("/groups/mine")
        self.client.get("/groups/discover")
