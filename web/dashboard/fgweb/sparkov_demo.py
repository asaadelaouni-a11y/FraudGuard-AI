import logging
import math
import requests

from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect

logger = logging.getLogger(__name__)

CATEGORIES = [
    ("entertainment", "Divertissement"),
    ("food_dining", "Restauration"),
    ("gas_transport", "Carburant et transport"),
    ("grocery_net", "Courses en ligne"),
    ("grocery_pos", "Courses en magasin"),
    ("health_fitness", "Sante et sport"),
    ("home", "Maison"),
    ("kids_pets", "Enfants et animaux"),
    ("misc_net", "Divers en ligne"),
    ("misc_pos", "Divers en magasin"),
    ("personal_care", "Soins personnels"),
    ("shopping_net", "Shopping en ligne"),
    ("shopping_pos", "Shopping en magasin"),
    ("travel", "Voyage")
]

DAYS = list(enumerate([
    "Lundi", "Mardi", "Mercredi",
    "Jeudi", "Vendredi", "Samedi",
    "Dimanche"
]))


class SparkovForm(forms.Form):

    amount = forms.FloatField(
        label="Montant",
        min_value=0,
        widget=forms.NumberInput(attrs={"step": "any"})
    )

    category = forms.ChoiceField(
        label="Categorie du commercant",
        choices=CATEGORIES
    )

    hour = forms.TypedChoiceField(
        label="Heure",
        choices=[
            (i, f"{i:02d}:00")
            for i in range(24)
        ],
        coerce=int
    )

    day_of_week = forms.TypedChoiceField(
        label="Jour de la semaine",
        choices=DAYS,
        coerce=int
    )

    customer_age = forms.IntegerField(
        label="Age du client",
        min_value=0,
        max_value=130
    )



    distance_band = forms.ChoiceField(
        label="Distance domicile-commercant",
        choices=[
            ("0-50", "0 a 50 km"),
            ("50-100", "Plus de 50 a 100 km"),
            ("100-200", "Plus de 100 a 200 km"),
            ("200+", "Plus de 200 km - Analyse manuelle")
        ]
    )

    def clean_distance_band(self):
        band = self.cleaned_data["distance_band"]

        if band not in ["0-50", "50-100", "100-200"]:
            raise forms.ValidationError(
                "Analyse manuelle requise : distance "
                "hors du domaine du modele."
            )

        return band

    def clean(self):
        data = super().clean()

        for name in ["amount"]:
            value = data.get(name)
            if value is not None and not math.isfinite(value):
                self.add_error(name, "Valeur invalide.")

        return data


EXAMPLES = {'fraud': {'amount': 878.77,
           'category': 'shopping_pos',
           'customer_age': 69,
           'day_of_week': 3,
           'distance_band': '0-50',
           'hour': 22},
 'normal': {'amount': 45.16,
            'category': 'grocery_pos',
            'customer_age': 38,
            'day_of_week': 4,
            'distance_band': '50-100',
            'hour': 7}}

@login_required
@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def sparkov_demo(request):

    result = None
    error = None

    if request.method == "POST":

        form = SparkovForm(request.POST)

        if form.is_valid():

            try:

                response = requests.post(
                    settings.FRAUD_API_URL + "/v3/predict",
                    params={"explain": "true"},
                    headers={
                        "X-API-Key": settings.FRAUD_API_KEY
                    },
                    json=form.cleaned_data,
                    timeout=(3, 90)
                )

                response.raise_for_status()
                result = response.json()

                result["risk_percent"] = (
                    result["risk_score"] * 100
                )

                result["threshold_percent"] = (
                    result["threshold"] * 100
                )

                result["is_fraud"] = (
                    result["predicted_class"] == 1
                )

                contributions = result[
                    "explanation"
                ]["contributions"]

                maximum = max(
                    [abs(c["contribution"])
                     for c in contributions] + [1e-12]
                )

                for c in contributions:

                    c["width"] = round(
                        abs(c["contribution"])
                        / maximum * 100
                    )

                    c["positive"] = (
                        c["contribution"] > 0
                    )

            except (
                requests.RequestException,
                ValueError,
                KeyError,
                TypeError
            ) as exc:

                logger.warning(
                    "Sparkov demo error: %s",
                    type(exc).__name__
                )

                result = None
                error = (
                    "Analyse indisponible. "
                    "Veuillez verifier le service API."
                )

    else:

        example = request.GET.get("example")

        form = SparkovForm(
            initial=EXAMPLES.get(example, {})
        )

    return render(
        request,
        "sparkov_demo.html",
        {
            "form": form,
            "result": result,
            "error": error
        }
    )
