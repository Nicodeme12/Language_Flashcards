from django.http import HttpResponse

def home(request):
    return HttpResponse("<h1>Hello Client!</h1><p>This is my first custom Django server response.</p>")