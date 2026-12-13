from flask import render_template, url_for


@app.errorhandler(500)
def handle_500_error(error):
    try:
        home_url = url_for("main.index")
    except Exception:
        home_url = "/"

    try:
        return render_template("errors/500.html", home_url=home_url), 500
    except Exception:
        return (
            f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
              <meta charset="UTF-8">
              <meta name="viewport" content="width=device-width, initial-scale=1.0">
              <title>500 Server Error – SugarBliss</title>
            </head>
            <body style="font-family:Poppins,sans-serif;text-align:center;padding:60px 20px;">
              <h1>500 Server Error</h1>
              <h2>Kitchen hiccup</h2>
              <p>Something unexpected happened on our end. Please try again in a moment.</p>
              <a href="{home_url}">Back to SugarBliss</a>
            </body>
            </html>
            """,
            500,
        )