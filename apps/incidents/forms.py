"""Formulários do app incidents.

Responsável pelo Módulo 1: Giovanna Sperandio (Scrum Master).
"""

from typing import Any

from django import forms
from django.core.exceptions import ValidationError

from apps.incidents.models.core import (
    MAX_LATITUDE,
    MAX_LONGITUDE,
    MIN_LATITUDE,
    MIN_LONGITUDE,
    Category,
    Incident,
    SystemConfiguration,
)


class IncidentForm(forms.ModelForm):
    """Formulário mobile-first para registro de ocorrências com GPS."""

    class Meta:
        model = Incident
        fields = ["title", "category", "description", "latitude", "longitude", "photo"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex.: Buraco na via próximo ao ponto de ônibus",
                }
            ),
            "category": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Detalhes opcionais sobre a ocorrência",
                }
            ),
            "latitude": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "any",
                    "placeholder": "-15.793889",
                }
            ),
            "longitude": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "any",
                    "placeholder": "-47.882778",
                }
            ),
            "photo": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                    "capture": "environment",
                }
            ),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialises the form restricting the category field to active categories only.

        Configures the ``category`` queryset to show only active categories
        (``is_active=True``) and marks ``description`` and ``photo`` as optional.

        Args:
            *args (Any): Positional arguments forwarded to ``ModelForm.__init__()``.
            **kwargs (Any): Keyword arguments forwarded to ``ModelForm.__init__()``.
                Precondition: ``"category"`` field exists after ``super().__init__()``.

        Returns:
            None: Category queryset is filtered and field requirements are set.
                Postcondition: ``self.fields["category"].queryset`` returns only
                active categories.
        """
        super().__init__(*args, **kwargs)
        assert "category" in self.fields, "Campo category deve existir no formulário."
        self.fields["category"].queryset = Category.objects.filter(is_active=True).order_by("name")
        self.fields["title"].required = True
        self.fields["title"].initial = ""
        self.fields["category"].required = True
        self.fields["latitude"].required = True
        self.fields["latitude"].initial = None
        self.fields["longitude"].required = True
        self.fields["longitude"].initial = None
        self.fields["description"].required = False
        self.fields["photo"].required = False

    def clean(self) -> dict[str, Any]:
        """Validates geographic coordinates against the active system configuration.

        Checks that latitude and longitude are within global WGS-84 bounds and
        within the bounding box of the active ``SystemConfiguration``. Also
        rejects titles composed solely of whitespace.

        Args:
            self (IncidentForm): The form instance being validated.
                Precondition: ``super().clean()`` returns a ``dict``.

        Returns:
            dict[str, Any]: The validated and normalised ``cleaned_data`` dictionary.
                Postcondition: ``isinstance(result, dict)``.

        Raises:
            ValidationError: If coordinates are outside the configured coverage area.
        """
        cleaned_data = super().clean()
        assert isinstance(cleaned_data, dict), "cleaned_data deve ser um dicionário."

        title = cleaned_data.get("title")
        if title is not None:
            normalized_title = title.strip()
            if not normalized_title:
                self.add_error("title", "O título da ocorrência é obrigatório.")
            else:
                cleaned_data["title"] = normalized_title

        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")

        if latitude is None or longitude is None:
            return cleaned_data

        if not MIN_LATITUDE <= latitude <= MAX_LATITUDE:
            self.add_error("latitude", "A latitude deve estar entre -90 e 90.")
        if not MIN_LONGITUDE <= longitude <= MAX_LONGITUDE:
            self.add_error("longitude", "A longitude deve estar entre -180 e 180.")

        config = SystemConfiguration.get_active()
        if config is not None and not self.errors:
            out_of_lat = not config.min_lat <= latitude <= config.max_lat
            out_of_lng = not config.min_lng <= longitude <= config.max_lng
            if out_of_lat:
                self.add_error(
                    "latitude",
                    f"Latitude fora da área permitida ({config.min_lat} a {config.max_lat}).",
                )
            if out_of_lng:
                self.add_error(
                    "longitude",
                    f"Longitude fora da área permitida ({config.min_lng} a {config.max_lng}).",
                )
            if out_of_lat or out_of_lng:
                raise ValidationError(
                    "As coordenadas informadas estão fora da área de cobertura configurada."
                )

        assert isinstance(cleaned_data, dict), "Retorno de clean() deve ser dict."
        return cleaned_data

    def _post_clean(self) -> None:
        """Runs model validation only when the form has no field errors.

        Prevents ``ModelForm._post_clean()`` from calling ``Incident.clean()``
        on an incomplete instance when field errors have already been recorded.

        Args:
            self (IncidentForm): The form instance during post-validation.
                Precondition: ``self.errors`` is accessible (evaluated during
                ``full_clean()``).

        Returns:
            None: Delegates to ``super()._post_clean()`` if no errors exist.
        """
        assert isinstance(self.errors, dict), "self.errors deve ser acessível."
        if self.errors:
            return
        super()._post_clean()
