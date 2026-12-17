// import { Outlet } from "react-router-dom";
// import RestaurantSidebar from "./RestaurantSidebar";
// import RestaurantHeader from "./RestaurantHeader";
// import "../../styles/restaurant/RestaurantLayout.css";

// const RestaurantLayout = () => {
//   return (
//     <div className="restaurant-layout">
//   <RestaurantSidebar />

//   <div className="restaurant-content-area">
//     <RestaurantHeader />

//     <main className="restaurant-main-content">
//       <Outlet />
//     </main>
//   </div>
// </div>
//   );
// };

// export default RestaurantLayout;




import { Outlet } from "react-router-dom";
import RestaurantSidebar from "./RestaurantSidebar";
import RestaurantHeader from "./RestaurantHeader";
import "../../styles/restaurant/RestaurantLayout.css";

const RestaurantLayout = () => {
  return (
    <div className="restaurant-layout">
      <RestaurantSidebar />

      <div className="restaurant-content-area">
        <RestaurantHeader />

        <main className="restaurant-main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default RestaurantLayout;
