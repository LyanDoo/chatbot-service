def save_profile(customer_profile, name = None, nickname = None, email = None, phone = None) -> str:
    """Save or update customer profile."""
    confirmation_msg = ""
    if name:
        customer_profile['name'] = name
        confirmation_msg += "Name has been added to database\n"
    else:
        confirmation_msg += "No name provided. Name skipped\n"

    if nickname:
        customer_profile['nickname'] = nickname
        confirmation_msg += "Nickname has been added to database"
    else:
        confirmation_msg += "No nickname provided. Nickname skipped\n"

    if email:
        customer_profile['email'] = email
        confirmation_msg += "Email has been added to database\n"
    else:
        confirmation_msg += "No email provided. Email skipped\n"

    if phone:
        customer_profile['phone'] = phone
        customer_profile['selected_phone_number'] = phone
        confirmation_msg += "Phone has been added to database\n"
    else:
        confirmation_msg += "No phone provided. Phone skipped\n"

    return confirmation_msg + "Customer Profile has been saved"