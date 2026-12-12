from accounts.models import User


def students_scope(user):
    """Foydalanuvchi ko'ra oladigan talabalar: admin — hammasi, dekan — fakulteti, tyutor — o'z talabalari."""
    qs = User.objects.filter(role=User.Role.STUDENT, is_staff=False, is_superuser=False, managed_faculty__isnull=True)
    if user.is_superuser or user.is_staff:
        return qs
    if user.is_dean:
        return qs.filter(faculty_id=user.managed_faculty_id)
    if user.is_tutor:
        return qs.filter(tutor_id=user.tutor_profile.pk)
    return qs.none()


def can_review(user, student):
    """Tasdiqlash/rad etish: faqat talabaning o'z tyutori (yoki superadmin)."""
    if user.is_superuser:
        return True
    return user.is_tutor and student.tutor_id == user.tutor_profile.pk
