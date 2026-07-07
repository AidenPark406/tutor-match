from flask import Blueprint, flash, redirect, render_template, url_for


main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def home():
    return render_template("main/home.html")


