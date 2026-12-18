
class Astronaut:

    def __init__(
        self,
        astronaut_id,
        name,
        age,
        specialization,
        experience
    ):

        if not isinstance(astronaut_id, str) or not astronaut_id.strip():
            raise ValueError("Invalid astronaut ID.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Astronaut name cannot be empty.")

        if type(age) is not int or not 18 <= age <= 70:
            raise ValueError("Age must be between 18 and 70.")

        if not isinstance(specialization, str) or not specialization.strip():
            raise ValueError("Specialization cannot be empty.")

        if type(experience) is not int or experience < 0:
            raise ValueError("Invalid experience.")

        if experience > age - 18:
            raise ValueError("Experience exceeds allowed years.")

        self._astronaut_id = astronaut_id.strip()
        self._name = name.strip()
        self._age = age
        self._specialization = specialization.strip()
        self._experience = experience
        self._assigned_mission = None

    @property
    def astronaut_id(self):
        return self._astronaut_id

    @property
    def name(self):
        return self._name

    @property
    def age(self):
        return self._age

    @property
    def specialization(self):
        return self._specialization

    @property
    def experience(self):
        return self._experience

    @property
    def assigned_mission(self):
        return self._assigned_mission

    @property
    def status(self):

        if self._assigned_mission is None:
            return "Available"

        return "Assigned"

    def is_available(self):
        return self._assigned_mission is None

    def assign_mission(self, mission_id):

        if not isinstance(mission_id, str) or not mission_id.strip():
            raise ValueError("Invalid mission ID.")

        if not self.is_available():
            raise ValueError(
                "Astronaut is already assigned to a mission."
            )

        self._assigned_mission = mission_id.strip()

        return f"{self.name} assigned successfully."

    def release_mission(self):

        if self.is_available():
            raise ValueError(
                "Astronaut has no assigned mission."
            )

        self._assigned_mission = None

        return f"{self.name} is now available."

    def get_details(self):

        return {
            "astronaut_id": self.astronaut_id,
            "name": self.name,
            "age": self.age,
            "specialization": self.specialization,
            "experience": self.experience,
            "status": self.status,
            "assigned_mission": self.assigned_mission
        }
