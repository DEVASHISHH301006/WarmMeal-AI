# WarmMeal AI — winter meal delivery planner

Cold weather makes a late delivery more than a scheduling problem. A community kitchen may have enough meals for everyone but too few vehicles to get them to every stop while they are still warm.

WarmMeal helps the coordinator plan before dispatch. Enter the orders, available vehicles, packaging, outside temperature and budget. The planner compares routes and shows which stops could miss the temperature target. A simulated delay lets the coordinator see what changes if a vehicle gets stuck.

In our Mumbai example, two vehicles can carry 290 of the 365 requested meals. Restoring a third allows the planner to assign all 365. AWS’s open-source Cedar engine checks the plan locally before the dispatcher can download the route sheet. An incomplete plan stays on hold.

The web app supports guest access, local accounts, address search and draggable map pins across India. It uses simulated demand and estimated temperatures. A kitchen would still need to measure food temperatures and verify actual travel conditions.
