from django.shortcuts import render, redirect
from django.views import View
from django.contrib.auth import login, logout, get_user_model
from django.contrib import messages
from django.core.exceptions import ValidationError
from apps.accounts.forms.auth_forms import OTPVerifyForm
from apps.accounts.services.auth_service import AuthService
from apps.accounts.services.google_auth import GoogleAuthService

User = get_user_model()

def normalize_identifier(identifier: str):
    """
    Normalizes phone numbers and emails.
    Supports +998901234567, 901234567, 998901234567, or user@example.com
    """
    raw = identifier.strip()
    if '@' in raw:
        return 'email', raw.lower()
    digits = ''.join(c for c in raw if c.isdigit())
    if len(digits) == 9:
        return 'phone', f"+998{digits}"
    elif len(digits) == 12 and digits.startswith('998'):
        return 'phone', f"+{digits}"
    elif raw.startswith('+'):
        return 'phone', f"+{digits}"
    return 'phone', raw

def parse_user_role(raw_role):
    val = (raw_role or '').strip().upper()
    if val == User.Role.SELLER:
        return User.Role.SELLER
    return User.Role.BUYER


def apply_selected_role(user, selected_role):
    """Apply chosen BUYER/SELLER role without demoting admins."""
    if not user or user.is_admin:
        return
    if selected_role in (User.Role.BUYER, User.Role.SELLER) and user.role != selected_role:
        user.role = selected_role
        user.save(update_fields=['role'])


class LoginView(View):
    template_name = 'accounts/login.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('home')

        selected_role = parse_user_role(request.GET.get('role') or request.session.get('selected_auth_role'))
        if request.GET.get('role'):
            request.session['selected_auth_role'] = selected_role

        # One-click Social Logins with specific account data
        social = request.GET.get('social')
        if social in ['google', 'facebook', 'apple']:
            social_name = social.capitalize()
            email = request.GET.get('email', '').strip().lower() or f"{social}.user@umum.uz"
            raw_name = request.GET.get('name', '').strip()

            # Smart formatting of full name (Ism va familiya)
            if not raw_name or raw_name == email.split('@')[0] or raw_name == f"{social_name} Foydalanuvchisi":
                import re
                clean_prefix = re.sub(r'\d+$', '', email.split('@')[0])
                words = clean_prefix.replace('.', ' ').replace('_', ' ').split()
                if words:
                    name = ' '.join(w.capitalize() for w in words)
                else:
                    name = f"{social_name} Foydalanuvchisi"
            else:
                name = raw_name

            # Check if an account already exists with this email
            user = User.objects.filter(email__iexact=email).first()
            if not user:
                # 1. AUTO-REGISTER new user via Social/Google
                dummy_phone = f"+99899{abs(hash(email)) % 9000000 + 1000000}"
                while User.objects.filter(phone=dummy_phone).exists():
                    dummy_phone = f"+99899{abs(hash(dummy_phone + 'g')) % 9000000 + 1000000}"
                user = User.objects.create_user(
                    phone=dummy_phone,
                    email=email,
                    full_name=name,
                    role=selected_role,
                    status=User.Status.ACTIVE
                )
                role_uz = 'Sotuvchi' if selected_role == User.Role.SELLER else 'Xaridor'
                messages.success(request, f"Xush kelibsiz! Siz {social_name} ({name}) orqali {role_uz} sifatida ro‘yxatdan o‘tdingiz.")
            else:
                # 2. LOGIN existing user via Social/Google - update full_name & role
                if name and (not user.full_name or user.full_name.strip() == '' or user.full_name == email.split('@')[0] or user.full_name == f"{social_name} Foydalanuvchisi" or user.full_name != name):
                    user.full_name = name
                    user.save(update_fields=['full_name'])
                if request.GET.get('role'):
                    apply_selected_role(user, selected_role)
                messages.success(request, f"Xush kelibsiz, {user.full_name or user.email}! ({user.role_label})")

            login(request, user)
            next_url = request.GET.get('next')
            return redirect(next_url or 'home')

        return render(request, self.template_name, {
            'next': request.GET.get('next', ''),
            'tab': request.GET.get('tab', 'login'),
            'selected_role': selected_role,
            'google_configured': GoogleAuthService.is_configured()
        })

    def post(self, request):
        action = request.POST.get('action', 'login')
        identifier = request.POST.get('identifier', '').strip()
        password = request.POST.get('password', '').strip()
        selected_role = parse_user_role(request.POST.get('role'))
        request.session['selected_auth_role'] = selected_role
        next_url = request.POST.get('next') or request.GET.get('next') or 'home'

        if not identifier:
            messages.error(request, "Iltimos, elektron pochta yoki telefon raqamingizni kiriting.")
            return render(request, self.template_name, {'identifier': identifier, 'tab': action, 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

        id_type, clean_id = normalize_identifier(identifier)

        # ----------------------------------------------------------------------
        # 1. REGISTRATION TAB
        # ----------------------------------------------------------------------
        if action == 'register':
            if not password or len(password) < 6:
                messages.error(request, "Parol kamida 6 ta belgidan iborat bo‘lishi kerak.")
                return render(request, self.template_name, {'identifier': identifier, 'tab': 'register', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

            # Check if user already exists
            user = None
            if id_type == 'email':
                user = User.objects.filter(email__iexact=clean_id).first()
            else:
                user = User.objects.filter(phone=clean_id).first()

            if user:
                messages.warning(request, "Ushbu telefon yoki email bilan allaqachon ro‘yxatdan o‘tilgan. Tizimga kiring.")
                return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

            # Create new user with chosen role
            if id_type == 'phone':
                new_user = User.objects.create_user(phone=clean_id, password=password, role=selected_role)
            else:
                dummy_phone = f"+998{abs(hash(clean_id)) % 900000000 + 100000000}"
                new_user = User.objects.create_user(phone=dummy_phone, email=clean_id, password=password, role=selected_role)

            login(request, new_user)
            role_uz = 'Sotuvchi' if selected_role == User.Role.SELLER else 'Xaridor'
            messages.success(request, f"Ro‘yxatdan o‘tish muvaffaqiyatli yakunlandi! Siz {role_uz} sifatida kirdingiz.")
            return redirect(next_url)

        # ----------------------------------------------------------------------
        # 2. LOGIN TAB (Password or SMS)
        # ----------------------------------------------------------------------
        if action == 'sms_request':
            if id_type != 'phone':
                messages.error(request, "SMS tasdiqlash kodi faqat telefon raqamiga yuboriladi.")
                return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})
            try:
                AuthService.request_otp(clean_id)
                request.session['auth_phone'] = clean_id
                return redirect('auth_verify')
            except ValidationError as e:
                messages.error(request, str(e.message if hasattr(e, 'message') else e))
                return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

        # Standard Password Login
        if not password:
            messages.error(request, "Iltimos, parolingizni kiriting.")
            return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

        user = None
        if id_type == 'email':
            user = User.objects.filter(email__iexact=clean_id).first()
        else:
            user = User.objects.filter(phone=clean_id).first()

        if user and user.check_password(password):
            if user.status == User.Status.BLOCKED:
                messages.error(request, "Ushbu hisob bloklangan. Administrator bilan bog‘laning.")
                return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})
            if request.POST.get('role'):
                apply_selected_role(user, selected_role)
            login(request, user)
            messages.success(request, f"Xush kelibsiz, {user.full_name or user.phone}! ({user.role_label})")
            return redirect(next_url)
        else:
            messages.error(request, "Elektron pochta/telefon yoki parol noto‘g‘ri kiritildi.")
            return render(request, self.template_name, {'identifier': identifier, 'tab': 'login', 'selected_role': selected_role, 'google_configured': GoogleAuthService.is_configured()})

class GoogleLoginView(View):
    """
    Initiates Google OAuth 2.0 flow if configured in .env,
    otherwise renders the interactive Google account chooser dialog.
    """
    def get(self, request):
        if request.GET.get('role'):
            request.session['selected_auth_role'] = parse_user_role(request.GET.get('role'))
        if GoogleAuthService.is_configured():
            auth_url, redirect_uri = GoogleAuthService.get_authorization_url(request)
            request.session['google_oauth_redirect_uri'] = redirect_uri
            return redirect(auth_url)
        # If not configured with Google Cloud yet, trigger the account selector
        role_param = request.session.get('selected_auth_role', User.Role.BUYER)
        return redirect(f'/auth/login/?open_google=1&role={role_param}')

class GoogleCallbackView(View):
    """
    Handles redirect callback from Google OAuth 2.0 servers.
    """
    def get(self, request):
        code = request.GET.get('code')
        error = request.GET.get('error')
        error_desc = request.GET.get('error_description')

        if error or not code:
            if error == 'access_denied':
                messages.error(
                    request,
                    "Google ruxsat bermadi (access_denied). "
                    "Ilovangiz Google Cloud'da 'Testing' holatida bo‘lgani uchun "
                    "Audience bo‘limida emailingizni 'Test users' ro‘yxatiga qo‘shing yoki ilovani 'Publish' qiling."
                )
            else:
                messages.error(request, f"Google orqali kirish bekor qilindi yoki xatolik: {error_desc or error or 'Kod topilmadi'}")
            return redirect('auth_login')

        try:
            redirect_uri = request.session.get('google_oauth_redirect_uri') or GoogleAuthService.get_redirect_uri(request)
            selected_role = parse_user_role(request.session.get('selected_auth_role'))
            user_info = GoogleAuthService.exchange_code_for_user_info(code, redirect_uri)
            if not user_info or not user_info.get('email'):
                messages.error(request, "Google profil ma’lumotlarini olishda xatolik yuz berdi.")
                return redirect('auth_login')

            email = user_info['email'].lower()

            # Google account'dan foydalanuvchining to'liq ism va familiyasini olish
            google_name = (user_info.get('name') or '').strip()
            given_name = (user_info.get('given_name') or '').strip()
            family_name = (user_info.get('family_name') or '').strip()

            if not google_name and (given_name or family_name):
                google_name = f"{given_name} {family_name}".strip()

            # Agar Google ism bermasa yoki faqat email prefiksi bo'lsa, chiroyli formatlash
            if not google_name or google_name.lower() == email.split('@')[0].lower():
                import re
                clean_prefix = re.sub(r'\d+$', '', email.split('@')[0])
                words = clean_prefix.replace('.', ' ').replace('_', ' ').split()
                if words:
                    google_name = ' '.join(w.capitalize() for w in words)
                else:
                    google_name = email.split('@')[0].capitalize()

            # Find or auto-register user
            user = User.objects.filter(email__iexact=email).first()
            if not user:
                dummy_phone = f"+99899{abs(hash(email)) % 9000000 + 1000000}"
                while User.objects.filter(phone=dummy_phone).exists():
                    dummy_phone = f"+99899{abs(hash(dummy_phone + 'g')) % 9000000 + 1000000}"
                user = User.objects.create_user(
                    phone=dummy_phone,
                    email=email,
                    full_name=google_name,
                    role=selected_role,
                    status=User.Status.ACTIVE
                )
                messages.success(request, f"Xush kelibsiz! Google ({google_name}) orqali {user.role_label} sifatida ro‘yxatdan o‘tdingiz.")
            else:
                # Foydalanuvchi avval ro'yxatdan o'tgan bo'lsa ham, Google'dagi haqiqiy ism-familiyasini yangilash
                if google_name and (not user.full_name or user.full_name.strip() == '' or user.full_name == email.split('@')[0] or user.full_name == 'Google Foydalanuvchisi' or user.full_name != google_name):
                    user.full_name = google_name
                    user.save(update_fields=['full_name'])
                if request.session.get('selected_auth_role'):
                    apply_selected_role(user, selected_role)
                messages.success(request, f"Xush kelibsiz, {user.full_name or user.email}! ({user.role_label})")

            login(request, user)
            return redirect('home')
        except Exception as e:
            messages.error(request, f"Google tizimi bilan aloqada xatolik: {e}")
            return redirect('auth_login')

class VerifyOTPView(View):
    template_name = 'accounts/verify.html'

    def get(self, request):
        phone = request.session.get('auth_phone')
        if not phone:
            return redirect('auth_login')
        form = OTPVerifyForm(initial={'phone': phone})
        return render(request, self.template_name, {'form': form, 'phone': phone})

    def post(self, request):
        phone = request.session.get('auth_phone')
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['code']
            try:
                result = AuthService.verify_otp(phone, code)
                user = result['user']
                if request.session.get('selected_auth_role'):
                    apply_selected_role(user, parse_user_role(request.session.get('selected_auth_role')))
                login(request, user)
                if 'auth_phone' in request.session:
                    del request.session['auth_phone']
                messages.success(request, f"Xush kelibsiz, {user.full_name or user.phone}! ({user.role_label})")
                next_url = request.GET.get('next')
                return redirect(next_url or 'home')
            except ValidationError as e:
                messages.error(request, str(e.message if hasattr(e, 'message') else e))
        return render(request, self.template_name, {'form': form, 'phone': phone})

class SwitchRoleView(View):
    """
    Allows switching between Xaridor (BUYER) and Sotuvchi (SELLER) anytime.
    """
    def post(self, request):
        return self._handle_switch(request)

    def get(self, request):
        return self._handle_switch(request)

    def _handle_switch(self, request):
        target_role = parse_user_role(request.POST.get('role') or request.GET.get('role'))
        next_url = request.POST.get('next') or request.GET.get('next') or request.META.get('HTTP_REFERER') or 'home'

        if not request.user.is_authenticated:
            request.session['selected_auth_role'] = target_role
            return redirect(f"/auth/login/?role={target_role}")

        if request.user.is_admin:
            messages.info(request, "Administrator hisobi barcha imkoniyatlarga ega.")
            return redirect(next_url)

        apply_selected_role(request.user, target_role)
        if target_role == User.Role.SELLER:
            messages.success(request, "Rolingiz «Sotuvchi» rejimiga o‘tkazildi! Endi e’lon joylashtirishingiz mumkin.")
        else:
            messages.success(request, "Rolingiz «Xaridor (Oluvchi)» rejimiga o‘tkazildi!")
        return redirect(next_url)

class LogoutView(View):
    def get(self, request):
        logout(request)
        messages.info(request, "Tizimdan muvaffaqiyatli chiqdingiz.")
        return redirect('home')
