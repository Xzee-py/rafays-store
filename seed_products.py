import sqlite3

DB_NAME = "shop.db"

# The items we want to start with
PRODUCTS_TO_ADD = [
    ("Mechanical Keyboard", 15000, "Blue switches, RGB", "keyboard.jpg"),
    ("Wireless Mouse", 4500, "2.4GHz, ergonomic", "mouse.jpg"),
    ("Gaming Headset", 8500, "7.1 Surround Sound", "headset.jpg"),
    ("Webcam", 6000, "1080p Full HD", "webcam.jpg")
]

def main():
    conn = sqlite3.connect(DB_NAME)
    # Only add them if the table is empty
    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    
    if count == 0:
        conn.executemany(
            "INSERT INTO products (name, price, desc, image) VALUES (?, ?, ?, ?)",
            PRODUCTS_TO_ADD
        )
        conn.commit()
        print("Inserted 4 starter products into shop.db")
    else:
        print("Products already exist in database. Skipping.")
    
    conn.close()

if __name__ == "__main__":
    main()