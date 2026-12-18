from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from groq import Groq
from .models import Itinerary
import json
import os
from django.conf import settings

client = Groq(api_key=settings.GROQ_API_KEY)






def generate_itinerary_ai(destination, start_date, duration, travellers, budget, style, interests):

    interests_str = ', '.join(interests) if interests else 'general sightseeing'

    prompt = f"""
You are an expert travel planner.

Create a detailed day-by-day travel itinerary.

TRIP DETAILS:
Destination: {destination}
Start date: {start_date}
Duration: {duration} days
Travellers: {travellers}
Budget: {budget}
Travel style: {style}
Interests: {interests_str}

Return ONLY one complete valid JSON object.

Required JSON structure:

{{
    "trip_title": "Trip Title",
    "destination": "{destination}",
    "duration": {duration},
    "travellers": "{travellers}",
    "budget_type": "{budget}",
    "summary": "Trip summary",
    "budget_breakdown": {{
        "hotels": "$350",
        "food": "$120",
        "activities": "$180",
        "transport": "$95",
        "total": "$745"
    }},
    "tips": [
        "Travel tip 1",
        "Travel tip 2",
        "Travel tip 3"
    ],
    "days": [
        {{
            "day": 1,
            "title": "Day Title",
            "theme": "Day theme",
            "activities": [
                {{
                    "time": "10:00 AM",
                    "title": "Activity name",
                    "description": "Activity description",
                    "category": "sightseeing",
                    "duration": "2 hours",
                    "cost": "$10",
                    "map_url": "https://maps.google.com/",
                    "tags": ["Culture", "Must-see"]
                }}
            ]
        }}
    ]
}}

IMPORTANT RULES:
1. Generate exactly {duration} days.
2. Each day must contain 4-6 activities.
3. Use real places in {destination}.
4. Use realistic timings and travel times.
5. Match activities with the selected budget.
6. Consider the traveller interests.
7. Use double quotes for JSON keys and strings.
8. Do not use trailing commas.
9. Do not include Markdown.
10. Return complete JSON only.
"""

    completion = client.chat.completions.create(
        model="openai/gpt-oss-120b",

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional travel planning API. "
                    "Return one complete valid JSON object only. "
                    "Never include Markdown or explanations."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],

        max_completion_tokens=8000,
        temperature=0.5,
        response_format={"type": "json_object"},
        reasoning_format="hidden",
    )

    choice = completion.choices[0]
    response = choice.message.content
    finish_reason = choice.finish_reason

    if not response or not response.strip():
        raise ValueError(
            f"Groq returned an empty response. "
            f"Finish reason: {finish_reason}"
        )

    try:

        data = json.loads(response)

        if not isinstance(data, dict):
            raise ValueError("Invalid itinerary JSON object.")

        if not isinstance(data.get("days"), list):
            raise ValueError("Itinerary days are missing.")

        if len(data["days"]) != duration:
            raise ValueError(
                f"Expected {duration} days, "
                f"but Groq generated {len(data['days'])} days."
            )

        return data

    except json.JSONDecodeError as e:

        start = max(0, e.pos - 300)
        end = min(len(response), e.pos + 300)

        error_context = response[start:end]

        print("\n========== ITINERARY JSON ERROR ==========")
        print("Error:", str(e))
        print("Line:", e.lineno)
        print("Column:", e.colno)
        print("Finish Reason:", finish_reason)
        print("Response Length:", len(response))
        print("Response near error:", error_context)
        print("==========================================\n")

        raise ValueError(
            f"Groq returned invalid JSON. "
            f"Finish reason: {finish_reason}. "
            f"Line: {e.lineno}, Column: {e.colno}. "
            f"Details: {error_context}"
        ) from e



@login_required(login_url='/users/login/')
def itinerary_home(request):
    my_itineraries = Itinerary.objects.filter(user=request.user)
    return render(request, 'itinerary/home.html', {'itineraries': my_itineraries})


@login_required(login_url='/users/login/')
def create_itinerary(request):
    if request.method == 'POST':
        destination = request.POST.get('destination', '')
        start_date = request.POST.get('start_date', '')
        duration = int(request.POST.get('duration', 5))
        travellers = request.POST.get('travellers', 'Couple')
        budget = request.POST.get('budget', 'Mid-range')
        style = request.POST.get('style', 'Balanced')
        interests = request.POST.getlist('interests')

        try:
            data = generate_itinerary_ai(
                destination, start_date, duration,
                travellers, budget, style, interests
            )
            itinerary = Itinerary.objects.create(
                user=request.user,
                destination=destination,
                start_date=start_date,
                duration_days=duration,
                travellers=travellers,
                budget=budget,
                travel_style=style,
                interests=interests,
                itinerary_data=data,
            )
            return redirect('itinerary:detail', pk=itinerary.pk)
        except Exception as e:
            return render(request, 'itinerary/create.html', {
                'error': f'Failed to generate itinerary: {str(e)}'
            })

    return render(request, 'itinerary/create.html', {'interests': INTERESTS})


@login_required(login_url='/users/login/')
def itinerary_detail(request, pk):
    itinerary = get_object_or_404(Itinerary, pk=pk, user=request.user)
    return render(request, 'itinerary/detail.html', {'itinerary': itinerary})


@login_required(login_url='/users/login/')
def delete_itinerary(request, pk):
    itinerary = get_object_or_404(Itinerary, pk=pk, user=request.user)
    itinerary.delete()
    return redirect('itinerary:home')

INTERESTS = [
    "Adventure",
    "Food & cuisine",
    "Culture & history",
    "Photography",
    "Wellness & spa",
    "Shopping",
    "Nature & trekking",
    "Nightlife",
    "Beaches",
    "Museums",
    "Religious sites",
    "Wildlife",
]


# NOTE:
# The file originally defined create_itinerary() twice.
# The POST-capable implementation above should be the only one.
# The duplicate form-only version has been removed to prevent overwriting.

