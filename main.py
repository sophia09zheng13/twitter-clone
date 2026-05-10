import sqlite3
import uvicorn
import re
import html

from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="school_project")

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


def check_credentials(request: Request):
    username = request.session.get("username")

    if username:
        return username

    cookie_username = request.cookies.get("username")

    if cookie_username:
        return cookie_username

    return None


@app.get("/", response_class=HTMLResponse)
def home(request: Request, page: int = 0):

    username = check_credentials(request)

    if page < 0:
        page = 0

    limit = 50
    offset = page * limit

    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    rows = cur.execute("""
    SELECT
        messages.id,
        messages.sender_id,
        messages.message,
        messages.created_at,
        messages.edited_at,
        users.username,
        users.age
    FROM messages
    JOIN users ON messages.sender_id = users.id
    ORDER BY messages.created_at DESC, messages.id DESC
    LIMIT ? OFFSET ? 
""", (limit, offset)).fetchall()

    con.close()

    posts = []
    for row in rows:
        posts.append({
            "id": row["id"],
            "sender_id": row["sender_id"],
            "text": convert_links(row["message"]),
            "raw_text": row["message"],
            "timestamp": row["created_at"],
            "edited_at": row["edited_at"],
            "username": row["username"],
            "age": row["age"],
            "image_url": f"https://robohash.org/{row['username']}.png?size=80x80"
        })

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "posts": posts,
            "is_logged_in": username is not None,
            "username": username,
            "user_id": get_logged_in_user_id(request),
            "page": page,
            "next_page": page + 1,
            "previous_page": page - 1,
            "has_previous": page > 0,
            "has_next": len(posts) == limit
        }
    )


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    username = check_credentials(request)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "is_logged_in": username is not None,
            "username": username,
            "user_id": get_logged_in_user_id(request)
        }
    )


@app.post("/login")
def do_login(request: Request, u: str = Form(...), p: str = Form(...)):
    print("LOGIN ATTEMPT:", u, p)

    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    user = cur.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (u, p)
    ).fetchone()

    print("USER FOUND:", user)

    con.close()

    if user:
        request.session["username"] = user["username"]
        request.session["user_id"] = user["id"]

        response = RedirectResponse(url="/", status_code=303)
        response.set_cookie(key="username", value=user["username"])
        return response

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "error": "Invalid username or password.",
            "is_logged_in": False,
            "username": None,
            "user_id": get_logged_in_user_id(request)
        }
    )


@app.get("/logout", response_class=HTMLResponse)
def logout(request: Request):
    request.session.clear()

    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("username")

    return response

@app.get("/create_user", response_class=HTMLResponse)
def create_user_page(request: Request):
    username = check_credentials(request)

    return templates.TemplateResponse(
        request=request,
        name="create_user.html",
        context={
            "is_logged_in": username is not None,
            "username": username,
            "user_id": get_logged_in_user_id(request)
        }
    )

@app.post("/create_user")
def do_create_user(
    request: Request,
    u: str = Form(...),
    p1: str = Form(...),
    p2: str = Form(...),
    age: int = Form(...)
):
    username = check_credentials(request)

    if p1 != p2:
        return templates.TemplateResponse(
            request=request,
            name="create_user.html",
            context={
                "error": "Passwords do not match.",
                "is_logged_in": username is not None,
                "username": username,
                "user_id": get_logged_in_user_id(request)
            }
        )

    con = sqlite3.connect("twitter_clone.db")
    cur = con.cursor()

    try:
        cur.execute(
            "INSERT INTO users (username, password, age) VALUES (?, ?, ?)",
            (u, p1, age)
        )
        con.commit()
    except sqlite3.IntegrityError:
        con.close()
        return templates.TemplateResponse(
            request=request,
            name="create_user.html",
            context={
                "error": "Username already exists.",
                "is_logged_in": username is not None,
                "username": username,
                "user_id": get_logged_in_user_id(request)
            }
        )

    con.close()
    return RedirectResponse(url="/login", status_code=303)

@app.get("/create_message", response_class=HTMLResponse)
def create_message_page(request: Request):
    username = check_credentials(request)

    if username is None:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="create_message.html",
        context={
            "is_logged_in": True,
            "username": username,
            "user_id": get_logged_in_user_id(request)
        }
    )


@app.post("/create_message")
def do_create_message(request: Request, msg: str = Form(...)):
    username = check_credentials(request)

    if username is None:
        return RedirectResponse(url="/login", status_code=303)

    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    user = cur.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    if user is None:
        con.close()
        return RedirectResponse(url="/login", status_code=303)

    cur.execute(
        "INSERT INTO messages (sender_id, message) VALUES (?, ?)",
        (user["id"], msg)
    )

    con.commit()
    con.close()

    return RedirectResponse(url="/", status_code=303)

def convert_links(text):
    # Escape everything first (prevents HTML injection)
    text = html.escape(text)

    # Regex to find URLs
    url_pattern = r"(https?://[^\s]+)"

    # Replace URLs with clickable links
    return re.sub(
        url_pattern,
        r'<a href="\1" target="_blank">\1</a>',
        text
    )

def get_logged_in_user_id(request: Request):
    return request.session.get("user_id")

@app.post("/delete_message/{message_id}")
def delete_message(request: Request, message_id: int):
    user_id = get_logged_in_user_id(request)

    if user_id is None:
        return RedirectResponse(url="/login", status_code=303)

    con = sqlite3.connect("twitter_clone.db")
    cur = con.cursor()

    cur.execute(
        "DELETE FROM messages WHERE id = ? AND sender_id = ?",
        (message_id, user_id)
    )

    con.commit()
    con.close()

    return RedirectResponse(url="/", status_code=303)

@app.post("/edit_message/{message_id}")
def edit_message(request: Request, message_id: int, new_msg: str = Form(...)):
    user_id = get_logged_in_user_id(request)

    if user_id is None:
        return RedirectResponse(url="/login", status_code=303)

    con = sqlite3.connect("twitter_clone.db")
    cur = con.cursor()

    cur.execute(
        """
        UPDATE messages
        SET message = ?, edited_at = CURRENT_TIMESTAMP
        WHERE id = ? AND sender_id = ?
        """,
        (new_msg, message_id, user_id)
    )

    con.commit()
    con.close()

    return RedirectResponse(url="/", status_code=303)

@app.post("/delete_account")
def delete_account(request: Request):
    user_id = get_logged_in_user_id(request)

    if user_id is None:
        return RedirectResponse(url="/login", status_code=303)

    con = sqlite3.connect("twitter_clone.db")
    cur = con.cursor()

    cur.execute(
        "DELETE FROM messages WHERE sender_id = ?",
        (user_id,)
    )

    cur.execute(
        "DELETE FROM users WHERE id = ?",
        (user_id,)
    )

    con.commit()
    con.close()

    request.session.clear()

    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("username")

    return response

#changing password:
@app.get("/change_password", response_class=HTMLResponse)
def change_password_page(request: Request):
    username = check_credentials(request)

    if username is None:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="change_password.html",
        context={
            "is_logged_in": True,
            "username": username
        }
    )


@app.post("/change_password")
def do_change_password(
    request: Request,
    old_password: str = Form(...),
    new_password1: str = Form(...),
    new_password2: str = Form(...)
):
    username = check_credentials(request)
    user_id = get_logged_in_user_id(request)

    if username is None or user_id is None:
        return RedirectResponse(url="/login", status_code=303)

    if new_password1 != new_password2:
        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "error": "New passwords do not match.",
                "is_logged_in": True,
                "username": username
            }
        )

    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    user = cur.execute(
        "SELECT * FROM users WHERE id = ? AND password = ?",
        (user_id, old_password)
    ).fetchone()

    if user is None:
        con.close()
        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "error": "Old password is incorrect.",
                "is_logged_in": True,
                "username": username
            }
        )

    cur.execute(
        "UPDATE users SET password = ? WHERE id = ?",
        (new_password1, user_id)
    )

    con.commit()
    con.close()

    return templates.TemplateResponse(
        request=request,
        name="change_password.html",
        context={
            "success": "Password changed successfully.",
            "is_logged_in": True,
            "username": username
        }
    )
#JSON FILES 
@app.get("/messages.json")
def messages_json():
    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    rows = cur.execute("""
        SELECT
            messages.id,
            messages.sender_id,
            messages.message,
            messages.created_at,
            messages.edited_at,
            users.username,
            users.age
        FROM messages
        JOIN users ON messages.sender_id = users.id
        ORDER BY messages.created_at DESC, messages.id DESC
        LIMIT 100
    """).fetchall()

    con.close()

    messages = []

    for row in rows:
        messages.append({
            "id": row["id"],
            "sender_id": row["sender_id"],
            "message": row["message"],
            "created_at": row["created_at"],
            "edited_at": row["edited_at"],
            "username": row["username"],
            "age": row["age"],
            "image_url": f"https://robohash.org/{row['username']}.png?size=80x80"
        })

    return JSONResponse(content=messages)
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8888, reload=True)