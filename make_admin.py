import sqlite3

DB_NAME = "shop.db"
# IMPORTANT: Put the email you used when you signed up on your website here!
EMAIL = "your_email_here@example.com" 

def main():
    conn = sqlite3.connect(DB_NAME)
    # This SQL command finds your user and flips the 'is_admin' switch from 0 to 1
    cur = conn.execute("UPDATE users SET is_admin = 1 WHERE email = ?", (EMAIL.lower(),))
    conn.commit()
    conn.close()

    if cur.rowcount > 0:
        print(f"Success! {EMAIL} is now an Admin.")
    else:
        print(f"Error: Could not find a user with the email {EMAIL}. Did you signup first?")

if __name__ == "__main__":
    main()