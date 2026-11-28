import os
import uuid

from flask import Flask, render_template, request
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


app = Flask(__name__)

UPLOAD_FOLDER = os.path.join("static", "images")
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_UPLOAD_SIZE = 10 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_SIZE

documents = [
    "This is the first document.",
    "This document is the second document.",
    "And this is the third one.",
    "Is this the first document?",
]

tfidf_vectorizer = TfidfVectorizer()
tfidf_matrix = tfidf_vectorizer.fit_transform(documents)


def allowed_image(filename):
    extension = os.path.splitext(secure_filename(filename))[1].lower()
    return extension in ALLOWED_EXTENSIONS


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        uploaded_file = request.files.get("file")
        if uploaded_file and uploaded_file.filename:
            if not allowed_image(uploaded_file.filename):
                return render_template("index.html", error="Поддерживаются только файлы изображений.")

            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            extension = os.path.splitext(secure_filename(uploaded_file.filename))[1].lower()
            saved_name = f"{uuid.uuid4().hex}{extension}"
            image_path = os.path.join(UPLOAD_FOLDER, saved_name)

            try:
                uploaded_file.save(image_path)
                # Verify the actual file content instead of trusting its extension or MIME type.
                with Image.open(image_path) as image:
                    image.verify()
            except (OSError, UnidentifiedImageError, ValueError):
                if os.path.exists(image_path):
                    os.remove(image_path)
                return render_template("index.html", error="Загруженный файл не является корректным изображением.")

            image_search_results = search_by_image(image_path)
            text_search_results = search_by_text(request.form.get("search_text", ""))

            return render_template(
                "index.html",
                image_search_results=image_search_results,
                text_search_results=text_search_results,
            )

    return render_template("index.html")


def search_by_image(image_path):
    # Возвращает список изображений из папки static/images.
    return sorted(
        filename for filename in os.listdir(UPLOAD_FOLDER)
        if os.path.isfile(os.path.join(UPLOAD_FOLDER, filename))
        and allowed_image(filename)
    )


def search_by_text(search_text):
    query_vector = tfidf_vectorizer.transform([search_text])
    similarities = cosine_similarity(query_vector, tfidf_matrix).flatten()
    indices = (-similarities).argsort()[:3]
    return [documents[i] for i in indices]


@app.errorhandler(413)
def request_entity_too_large(_error):
    return render_template("index.html", error="Размер файла превышает 10 МБ."), 413


if __name__ == "__main__":
    app.run(debug=False)
