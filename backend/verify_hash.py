from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

print("admin match:", pwd_context.verify("admin123", "$2b$12$FgsQG7lN.8w33TAXknLibOAqzz9qq7VryTJm8gQi7ss0ZEnLKhLca"))
print("student match:", pwd_context.verify("student123", "$2b$12$Ildskk5DV0VdQQ71cnatKO3fVoVL3qaMFAvA2/VjyLvgqRQcUCHpe"))
