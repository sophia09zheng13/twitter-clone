import sqlite3
import uvicorn

from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse, HTMLResponse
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
def home(request: Request):
    username = check_credentials(request)

    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    rows = cur.execute("""
        SELECT
            messages.message,
            messages.created_at,
            users.username,
            users.age
        FROM messages
        JOIN users ON messages.sender_id = users.id
        ORDER BY messages.created_at DESC
    """).fetchall()

    con.close()

    posts = []
    for row in rows:
        posts.append({
            "text": row["message"],
            "timestamp": row["created_at"],
            "username": row["username"],
            "age": row["age"]
        })

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "posts": posts,
            "is_logged_in": username is not None,
            "username": username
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
            "username": username
        }
    )


@app.post("/login")
def do_login(request: Request, u: str = Form(...), p: str = Form(...)):
    con = sqlite3.connect("twitter_clone.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    user = cur.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (u, p)
    ).fetchone()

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
            "username": None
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
            "username": username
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
                "username": username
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
                "username": username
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
            "username": username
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


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8888, reload=True)