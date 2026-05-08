#!/usr/bin/python3
'''
Create a database for the Twitter project.
'''

import sqlite3
import argparse
import random

parser = argparse.ArgumentParser(description='Create a database for the twitter project')
parser.add_argument('--db_file', default='twitter_clone.db')
args = parser.parse_args()

con = sqlite3.connect(args.db_file)
cur = con.cursor()

# create users table
cur.execute('''
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    age INTEGER
);
''')
con.commit()

cur.execute(
    "INSERT INTO users (username, password, age) VALUES (?, ?, ?)",
    ("sophia", "12345", 18)
)
# create messages table
cur.execute('''
CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    sender_id INTEGER NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    edited_at TIMESTAMP
);
''')
con.commit()

# sample messages
sample_messages = [
    "Hello world!",
    "I love building web apps.",
    "SQL is the best!!",
    "FastAPI is pretty cool.",
    "Today was a good day.",
    "I can't believe this works.",
    'This message has a "double quote".',
    'This message has both a single quote \' and a double quote ".',
    "Check this out: https://google.com",
    "Here is another link: https://github.com",
    "<script>alert('hacked')</script>",
    "Debugging is frustrating but useful.",
    "Learning to code takes practice.",
    "This is a random message.",
    "I am testing my Twitter clone."
]

first_names = [
    "Sophia", "Liam", "Emma", "Noah", "Olivia",
    "Mason", "Ava", "Lucas", "Mia", "Ethan",
    "Isabella", "James", "Charlotte", "Benjamin", "Amelia",
    "Elijah", "Harper", "Daniel", "Evelyn", "Henry"
]

last_names = [
    "Smith", "Johnson", "Brown", "Taylor", "Lee",
    "Wilson", "Martin", "Clark", "Hall", "Young",
    "Allen", "King", "Wright", "Scott", "Green"
]

used_usernames = set()

# create 200 users
while len(used_usernames) < 200:
    first = random.choice(first_names)
    last = random.choice(last_names)
    number = random.randint(1, 9999)

    username = f"{first}{last}{number}"

    # avoid duplicates
    if username in used_usernames:
        continue

    used_usernames.add(username)

    password = f"password{number}"
    age = random.randint(13, 90)

    cur.execute(
        "INSERT INTO users (username, password, age) VALUES (?, ?, ?)",
        (username, password, age)
    )

con.commit()

# create 200 messages per user = 40,000 messages
for user_id in range(1, 201):
    for j in range(200):
        message = random.choice(sample_messages)

        cur.execute(
            "INSERT INTO messages (sender_id, message) VALUES (?, ?)",
            (user_id, message)
        )

con.commit()
con.close()

print("Created 200 users and 40,000 messages.")